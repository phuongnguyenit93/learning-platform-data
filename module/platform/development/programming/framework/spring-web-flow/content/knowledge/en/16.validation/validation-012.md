# Blocking Transitions When the Model Is Invalid

In the **Data Validation** chapter, `view-state` validation ensures the flow advances to the next step only when the model satisfies the required rules. When a user sends an event such as `continue` or `submit`, Spring Web Flow can bind form data into the model, run validation, and only then execute the transition. If validation detects errors, the flow stays on the current `view-state` and passes error messages back to the view so the user can fix them.

The `SPRING_WEB_FLOW` module uses states, events, transitions, and subflows to model multi-step web journeys, while covering form binding, validation, scope and session management, Spring MVC integration, testing, and flow recovery. Blocking transitions at the right boundary prevents incomplete data from reaching review or confirmation steps. Still, `view-state` validation is only a UI-flow and UX safeguard; critical business rules must still be enforced in the service/domain layer before persisting data.

## 1. Validation sits between binding and transition

A `view-state` is typically bound to a model, such as `booking` for a reservation form. When a user sends a transition event, processing proceeds roughly as follows:

1. The flow receives the event submitted from the view.
2. If binding is enabled, request data is bound into the model per binder configuration.
3. If validation is enabled, Spring Web Flow checks the model via the configured validator mechanism or matching validation method.
4. If errors exist, the flow does not execute the transition; the current `view-state` re-renders with error messages.
5. If no errors exist, the transition runs and the flow moves to the target state.

```mermaid
flowchart TD
    A[User sends event continue] --> B[Bind form data into model]
    B --> C[Run validation]
    C --> D{Errors?}
    D -->|Yes| E[Stay in view state]
    E --> F[Display error messages]
    F --> A
    D -->|No| G[Execute transition]
    G --> H[Move to next state]
```

This is why validation must run before the transition. If checks ran only after entering the review state, the flow would have to backtrack and reprocess data already treated as valid at the prior step.

## 2. Enabling validation on a transition

The `validate` attribute on a transition from a `view-state` controls whether validation runs before switching states. For transitions requiring valid data, you can declare `validate="true"` explicitly:

```xml
<var name="booking" class="com.example.web.BookingForm" />

<view-state id="enterDetails"
            view="booking/details"
            model="booking">
    <transition on="continue"
                to="review"
                bind="true"
                validate="true" />
</view-state>

<view-state id="review" view="booking/review">
    <transition on="confirm" to="completed" />
    <transition on="back" to="enterDetails" />
</view-state>
```

When the user sends `continue`, the flow binds the form into `booking`, runs validation, and reaches `review` only when no errors occur. If validation fails, the transition does not execute and `booking/details` re-renders so the user can correct the inputs.

For transitions from a `view-state`, validation is normally enabled by default. Writing `validate="true"` explicitly clarifies intent in the flow definition and signals to readers that this boundary enforces data validation. Confirm defaults and exact configuration against the Spring Web Flow version your application uses.

## 3. Writing a state-based validation method

One way to integrate validation in Spring Web Flow is placing a convention-named validation method on the model object. The method name consists of `validate` plus the capitalized state name. For example, for a state with ID `enterDetails`, the method is `validateEnterDetails`, taking a `ValidationContext` parameter.

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.binding.validation.ValidationContext;

public class BookingForm {

    private String guestName;
    private LocalDate checkIn;
    private int guestCount;

    public void validateEnterDetails(ValidationContext context) {
        MessageContext messages = context.getMessageContext();

        if (guestName == null || guestName.trim().isEmpty()) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("guestName")
                    .defaultText("Please enter guest name.")
                    .build());
        }

        if (checkIn == null || !checkIn.isAfter(LocalDate.now())) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkIn")
                    .defaultText("Check-in date must be in the future.")
                    .build());
        }

        if (guestCount < 1 || guestCount > 8) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("guestCount")
                    .defaultText("Guest count must be between 1 and 8.")
                    .build());
        }
    }

    // getters and setters
}
```

The validation method adds errors to `MessageContext`. `source` should match the form property name so the view attaches the error to the right field. When the message context contains errors, Spring Web Flow treats validation as failed and keeps the flow on the current `view-state`.

The method name must match the state ID exactly by convention. If `enterDetails` is renamed to `editBookingDetails`, update the method accordingly. When multiple states share one model, each state may need its own rules; avoid stuffing every condition into one generic method if each step has distinct requirements.

The example above illustrates form-level validation. In real applications, handle time zones and business dates per system policy instead of assuming the server clock is always the sole business time source.

## 4. Using Spring Validator or Bean Validation

Convention validation methods suit rules tied to a specific state. Applications can also use Spring validators or Bean Validation (`javax.validation` / Jakarta Bean Validation depending on library version).

A Spring `Validator` typically inspects the object and adds errors to `Errors`:

```java
public class BookingFormValidator implements Validator {

    @Override
    public boolean supports(Class<?> type) {
        return BookingForm.class.isAssignableFrom(type);
    }

    @Override
    public void validate(Object target, Errors errors) {
        BookingForm form = (BookingForm) target;

        if (form.getGuestName() == null
                || form.getGuestName().trim().isEmpty()) {
            errors.rejectValue("guestName", "booking.guestName.required");
        }

        if (form.getGuestCount() < 1) {
            errors.rejectValue("guestCount", "booking.guestCount.minimum");
        }
    }
}
```

The validator must be registered in the validation configuration used by Spring Web Flow, typically through flow builder services. Exact registration depends on your Java/XML configuration and Spring Web Flow version. When using Bean Validation, a matching provider and validator must be integrated into the application configuration; simply putting annotations on a class does not make them run if no provider is configured.

Example DTO using annotations:

```java
public class BookingForm {

    @NotBlank(message = "Please enter guest name.")
    private String guestName;

    @NotNull(message = "Please select a check-in date.")
    @Future(message = "Check-in date must be in the future.")
    private LocalDate checkIn;

    @Min(value = 1, message = "At least one guest is required.")
    @Max(value = 8, message = "Cannot book for more than eight guests.")
    private int guestCount;

    // getters and setters
}
```

These annotations express constraints on fields. For rules spanning multiple fields, such as check-out date after check-in date, use a class-level constraint or custom validator. Pick one consistent mechanism and ensure Spring Web Flow is configured to actually invoke that validator.

## 5. Validation errors and message context

`MessageContext` holds messages tied to the current flow execution pass. Validation methods or validators can add field-level or general errors. The view then reads the message context to display errors.

Example of a field-attached error:

```java
messages.addMessage(new MessageBuilder()
        .error()
        .source("checkIn")
        .defaultText("Invalid check-in date.")
        .build());
```

An error with `source` set to `checkIn` renders next to the check-in date field. A general error not tied to a single field can be added with `MessageBuilder` without calling `source`, suitable for errors involving multiple fields or the whole form.

With JSP/Spring MVC views, the application uses tags for rendering errors and messages per view setup. With Thymeleaf or other view technologies, map the message context and model into the view per that integration. Error text should guide the user on fixing inputs and avoid leaking internal details like SQL statements, stack traces, or class names.

Use message codes and a `MessageSource` to support multiple languages. For example, `booking.checkIn.future` can resolve to Vietnamese or other localized text. Never include sensitive user data in error messages or logs.

## 6. Distinguishing binding errors, validation errors, and business errors

These error types arise at different stages and must be handled in the proper layer.

| Error type | Example | How to handle |
|---|---|---|
| Binding/conversion error | String `abc` cannot convert to `LocalDate` | Display input error; do not advance |
| Validation error | Valid date type but in the past | Add field/global message; stay on `view-state` |
| Business rule error | Room just sold out or booking was cancelled | Check in service/domain; return business outcome and branch accordingly |
| Authorization error | User does not own the booking being edited | Reject at security/service boundary; never rely on view validation |
| Infrastructure error | Database or external service unresponsive | Handle timeout/exception and retry/recovery policies |

Binding errors can occur before the validator receives a properly typed model. Therefore, do not assume the validation method always receives fully converted data. Handle `null` and missing state safely in validation methods, and configure proper converters/formatters.

`view-state` validation does not replace rechecking in the service. Data can change between opening the form and submitting it. For instance, a room might be open when the page loads yet booked by someone else before the user clicks confirm. The service must recheck availability inside a transaction at write time.

## 7. Choosing which transitions need validation

Not every event on the same view requires validation. `continue` or `confirm` events normally need valid data. `cancel` may not need form data; `back` may want to retain inputs while permitting an incomplete form.

```xml
<view-state id="enterDetails"
            view="booking/details"
            model="booking">

    <transition on="continue"
                to="review"
                bind="true"
                validate="true" />

    <transition on="back"
                to="chooseOptions"
                bind="true"
                validate="false" />

    <transition on="cancel"
                to="cancelled"
                bind="false"
                validate="false" />
</view-state>
```

In this example:

- `continue` binds and validates so it reaches review only when the form is valid.
- `back` still binds to keep entered values while skipping validation, allowing back navigation on an incomplete form.
- `cancel` skips both binding and validation because cancelling does not depend on current form input.

`validate="false"` disables only automatic validation on that transition. It does not skip authorization or business rules inside subsequent actions/services. If a transition invokes a service with side effects, the service must still validate resource state and permissions.

## 8. Multi-step validation within one journey

In multi-step forms, each `view-state` should validate the data needed for the next step to proceed properly. You do not need to validate the entire profile on step one when some fields appear only in later steps.

Example journey:

1. `enterCustomer`: validate name and contact info.
2. `choosePlan`: validate service plan and eligibility conditions.
3. `reviewApplication`: confirm full data and recheck related rules.
4. `submitApplication`: service verifies permissions, write-time validity, and saves the application in a transaction.

State-based validation can use `validateEnterCustomer`, `validateChoosePlan`, or dedicated per-model validators. Let each step validate the subset of data it owns. Before the final operation, the service/domain must still verify all business invariants because state may have changed or another entry point may bypass the flow.

Cross-field rules can be checked at the review step once all values are present. For example, start date must precede end date, or the plan must be compatible with the customer's region. If errors are found, attach messages to fields or a global alert and keep the user at an appropriate step to correct them.

## 9. When validation fails and the flow blocks advancement

The flow stays in the `view-state` whenever the validator records validation errors. The user is re-rendered the same view and can resubmit the event after fixing errors. Ensure the view still has everything needed to render the form and errors without wiping already-entered valid values.

Points to check:

- The submitted event matches a transition declared in the `view-state`.
- Validation is enabled on the transition being checked.
- The model is specified accurately in `view-state`'s `model` attribute.
- Binding and converters map field names and data types properly.
- The validator is registered or the validation method matches the state-ID naming convention.
- Error message `source` matches property names if rendering errors next to fields.
- No irreversible side effects run before validation finishes.

If a validation method is never called, inspect the state ID and method name, the model attached to `view-state`, validator registration, actual events/transitions, and library version. Never work around it by moving validation after the transition, as that breaks the step-blocking boundary.

## 10. Testing transition blocking

Good tests verify both rendered feedback and that the transition is genuinely blocked. Checking only that a message was added to the context is not enough if a misconfiguration still lets the flow advance to the target state.

| Scenario | What to verify |
|---|---|
| Submit valid data | Validator runs, no errors, and flow reaches target state |
| Submit missing or invalid data | Flow stays on `view-state`; error recorded in message context |
| Field-attached error | View displays error on the right field |
| Cross-field error | Global message or error on the appropriate field displays |
| Binding/conversion failure | Does not advance; input error displays |
| `validate=false` transition | Automatic validator does not block that event; separate business checks still run |
| Cancel or Back event | `bind`/`validate` behavior matches design |
| Data changes before write | Service rechecks and handles conflict in business logic |
| Validator throws exception | Exception handled per policy; never mistaken for validation success |

Spring Web Flow provides test support to launch flows, send events, and inspect the current state. Exact APIs depend on version. Combine unit tests for validation methods/validators with integration tests for flow definitions to prove transitions are blocked on errors.

Example assertions needed in tests (pseudocode):

```java
// Invalid data: remain on enterDetails.
assertThat(flow.currentState()).isEqualTo("enterDetails");
assertThat(flow.messageContext().hasErrorMessages()).isTrue();

// Valid data: transition executes.
assertThat(validFlow.currentState()).isEqualTo("review");
assertThat(validFlow.messageContext().hasErrorMessages()).isFalse();
```

This is pseudocode showing what to assert; creating executions, sending events, and accessing message context must use your project version's test API. Test both validation methods and flow XML to catch cases where a validator works standalone yet is never invoked in the actual flow setup.

## 11. Common design mistakes

### Validating only in the browser

HTML `required` or JavaScript improves UX, yet clients can bypass them or send direct requests. Server-side validation remains mandatory.

### Disabling validation on transitions requiring valid data

If `continue` or `confirm` sets `validate="false"`, the flow can advance with a model violating step conditions. Disable validation only on events that genuinely need no form data and are safeguarded elsewhere.

### Using validation for authorization

Validation handles invalid input; authorization decides whether the user may perform an action. Permission checks must execute at the security/service boundary, even when the form passed validation.

### Running side effects before validation

Never create orders, charge money, or send irreversible notifications while the model can still fail validation. Perform side effects only after checks pass and within proper transaction/idempotency boundaries.

### Ignoring binding errors

The validator may not receive converted values as expected. Configure converters and binding-error messages, and handle `null`/missing values safely.

### Merging all rules into one huge validator

Oversized validators are hard to understand and may check fields not yet entered on the current step. Split validation by state and keep final invariants in the domain/service layer.

## 12. Checklist before allowing transitions

Before finalizing a `view-state`, verify:

1. The model is properly attached to the `view-state` and holds only fields needed for the form.
2. Transitions needing binding and validation are clearly declared.
3. Validation method names match state IDs or validators are properly registered.
4. Binding errors, validation errors, and business errors are separated.
5. Messages have accurate field `source`s and clear guidance for users to fix inputs.
6. Back/Cancel events have `bind`/`validate` policies matching intended behavior.
7. Services/domain re-verify permissions and invariants at write time.
8. No major side effects execute before validation completes.
9. Tests verify both blocked transitions and successful transitions.

## Conclusion

Validation on a `view-state` transition acts as the boundary letting Spring Web Flow block advancement when the model is invalid. Form data is bound, the validator runs, and if errors occur the flow remains on the current view to render messages; only when validation passes does the transition proceed.

Choose state-named validation methods, Spring Validators, or Bean Validation according to your application's architecture; attach errors to the message context and test the state after every event. Form validation provides a clear multi-step UX, while the service/domain layer still enforces permissions and business rules before saving so data stays accurate across every call path.
