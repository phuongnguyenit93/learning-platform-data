# Distinguishing Binding Errors from Data Validation Errors

## Context and Objectives

This lesson belongs to the **Form Binding** chapter of the `SPRING_WEB_FLOW` module. Spring Web Flow models multi-step web journeys with states, events, transitions, and subflows. In each view state, user-submitted data must be converted into model properties before the application can validate business rules. These two tasks are related yet distinct: **binding** turns raw input into typed values; **validation** evaluates whether those values satisfy application requirements.

Without distinguishing the two error types, teams easily end up writing validators to handle unconverted values, displaying errors in the wrong place, or letting flows transition states when data violates business constraints. This lesson puts both error kinds in their proper sequence within Spring Web Flow's form-processing lifecycle.

After this lesson, you will be able to:

- Explain how request parameters bind onto a view state's model.
- Identify conversion/property-assignment errors versus data-rule validation errors.
- Design error messages attached to the right field and right root cause.
- Configure binders, validators, and transitions so the flow advances only when data is valid.
- Test binding, validation, and combined cases independently.

## 1. Binding and Validation Answer Two Different Questions

When a user submits a form, the application must answer two questions in order:

1. **Binding:** Can the received value be converted to the type required by the model and written to the target property?
2. **Validation:** Once bound values exist, do they satisfy screen and business rules?

Binding handles translating HTTP payloads (typically strings) into Java types, resolving the right property, and assigning the value. Validation handles the meaning of the values: is the quantity within allowed bounds, is the end date after the start date, or is the user eligible for the action?

For example, consider a booking form with fields:

- `numberOfGuests`: guest count, type `Integer`.
- `checkIn`: check-in date, type `LocalDate`.
- `checkOut`: check-out date, type `LocalDate`.

The following scenarios illustrate the boundary between the two error types:

| Submitted data | Binding result | Validation result |
| --- | --- | --- |
| `numberOfGuests=abc` | Error: string `abc` cannot convert to `Integer` | Cannot evaluate guest count rule on an unconverted value |
| `numberOfGuests=0` | Success: value becomes integer `0` | Error: guest count must be greater than 0 |
| `checkIn=2026-12-20`, `checkOut=2026-12-18` | Success: both dates convert cleanly | Error: check-out date must be after check-in date |
| `numberOfGuests=2`, valid dates | Success | Success if all other rules pass |
| `checkIn=tomorrow` | Error: string cannot convert to a date under supported formats | Cannot check date ordering without a valid check-in date |

A value can bind cleanly yet remain invalid under business rules. Conversely, when binding fails, a validator should not attempt to interpret the raw input string as though the model had received a properly typed value.

## 2. How Does Binding Work in Spring Web Flow?

A view state can specify a `model` used to receive form data. When a submit event arrives, Spring Web Flow reads request parameters, applies binding and conversion rules, and writes values onto allowed model properties.

For example, a flow uses model `booking` in a view state:

```xml
<view-state id="enterBookingDetails" model="booking">
    <binder>
        <binding property="numberOfGuests"/>
        <binding property="checkIn"/>
        <binding property="checkOut"/>
    </binder>

    <transition on="submit" to="review" validate="true"/>
</view-state>
```

The `binder` section declares which properties the form may bind. This controls the scope of data written into the model. In real forms, expose only properties users are allowed to change; never add fields such as computed price, payment status, ownership, or approval flags merely because they exist on the object.

The Java model might look like:

```java
public class Booking {
    private Integer numberOfGuests;
    private LocalDate checkIn;
    private LocalDate checkOut;

    // getters and setters
}
```

HTTP values usually arrive as strings. The `ConversionService` or conversion mechanism configured for the app translates strings into property types. For example:

- `"3"` converts to `Integer.valueOf(3)`.
- `"2026-12-20"` converts to `LocalDate` if the converter/formatter supports that format.
- `"three"` cannot convert to an integer.
- `"20-13-2026"` is not a valid date under the configured date format.

When conversion or assignment fails, binding attaches an error to the property. The model may keep its old value or default value; do not treat that retained value as valid user-submitted input.

### Restricting Bindable Properties

The binder helps govern form input entering the model. If the model contains more properties than UI fields, explicitly declare which properties may receive data. Merely hiding an input in the UI does not protect a server property: users can append extra HTTP parameters themselves.

For nested data, collections, or child objects, evaluate which property paths may bind, bound collection sizes, and check edge-case indices. Never allow forms to write directly into sensitive object structures without control.

### Common Binding Errors

| Cause | Example | How to handle |
| --- | --- | --- |
| Wrong data type | Sending `abc` for an integer property | Show a message requesting a number; stay on the form so the user can fix it |
| Wrong format | Sending a date not matching the formatter | State the accepted date format |
| Value exceeds conversion range | Number too large for target type | Report that the value is outside the accepted range |
| Missing field marked required in binder | Request lacks a parameter marked required in binding config | Check input names and submit required fields |
| Unable to write property | Setter or property path unusable | Fix model/binder and inspect configuration errors |

An empty value is not always a binding error. Depending on target type and converter, an empty string may become `null`, an empty string, or something else. If conversion to `null` succeeds, a "must not be blank" rule typically belongs to validation. If the binder marks the field required and the parameter is missing, that may error during binding. Check your configuration and target types rather than lumping every empty case into one cause.

## 3. Validation Checks Already-Bound Values

After binding produces a model with properly typed fields, validation enforces application rules. Typical rules include:

- Mandatory fields must have values.
- Quantities must lie within allowed limits.
- Start dates cannot be in the past.
- Check-out dates must follow check-in dates.
- Two confirmation fields must match.
- The user must be authorized or meet business eligibility to continue.

Some rules inspect a single field; others compare multiple fields or call a business service. For instance, `numberOfGuests=0` is a valid integer by type, yet violates booking rules.

### Validation in a View State

Spring Web Flow supports triggering validation when processing a view-state transition. You can explicitly set `validate="true"` on the submit transition to validate the model before moving to the next state.

One common implementation places a validation method named after the view state on the model. For example, for state `enterBookingDetails`, the method can be `validateEnterBookingDetails` taking `ValidationContext`:

```java
public void validateEnterBookingDetails(ValidationContext context) {
    MessageContext messages = context.getMessageContext();

    if (numberOfGuests == null || numberOfGuests < 1) {
        messages.addMessage(
            new MessageBuilder()
                .error()
                .source("numberOfGuests")
                .code("booking.guests.minimum")
                .defaultText("Number of guests must be at least 1.")
                .build()
        );
    }

    if (checkIn != null && checkOut != null
            && !checkOut.isAfter(checkIn)) {
        messages.addMessage(
            new MessageBuilder()
                .error()
                .source("checkOut")
                .code("booking.dateOrder")
                .defaultText("Check-out date must be after check-in date.")
                .build()
        );
    }
}
```

This example shows adding errors to `MessageContext` via `MessageBuilder`. In a real project, place the method on the right model/bean according to your validation mechanism, follow the view-state naming convention, and ensure the validator runs when the submit transition is processed.

If the project uses Spring `Validator`, Bean Validation, or a custom validator, wire that integration explicitly. Annotations like `@NotNull`, `@Min`, or `@Size` take effect only when a validation engine is actually invoked; merely placing annotations on the model does not guarantee every form submit is checked automatically.

### Common Validation Errors

| Rule | Bound value | Error |
| --- | --- | --- |
| Minimum guest count is 1 | `0` | Number of guests must be at least 1 |
| Maximum guest count is 8 | `12` | Each booking allows at most 8 guests |
| Check-out must follow check-in | Both dates validly formatted, yet check-out is earlier | Check-out date must be after check-in date |
| Confirmation code must match | Two strings both bound cleanly, yet differ | Confirmation codes do not match |
| Booked user must be eligible | ID and data converted cleanly | User is ineligible under policy |

Validation may need to query database or service data. In that case, separate business logic into appropriate services/validators, handle service errors cleanly, and avoid redundant service calls on every validation pass. When checks rely on time-sensitive state, re-verify them at final persistence time to prevent race conditions.

## 4. Processing Order on Form Submission

A typical submit cycle inside a view state includes these steps:

1. Browser submits an event, usually `submit`, with form fields.
2. Spring Web Flow identifies the active view state and model.
3. The binder reads permitted request parameters and converts values to model types.
4. If binding has errors, errors are recorded for display; the transition should not proceed as if the model bound completely.
5. If binding succeeds and the transition requires validation, the validator checks data rules.
6. If validation has errors, the flow stays in the current view state so the user can fix the form.
7. If no blocking errors remain, the transition executes and the flow moves to the next state.

```mermaid
flowchart TD
    A["User submits form"] --> B["Read request parameters"]
    B --> C["Bind and convert onto model"]
    C --> D{"Binding succeeded?"}
    D -- "No" --> E["Record binding errors"]
    E --> F["Re-render view state"]
    D -- "Yes" --> G["Run validation if transition requires"]
    G --> H{"Validation errors?"}
    H -- "Yes" --> I["Record data rule errors"]
    I --> F
    H -- "No" --> J["Execute transition"]
    J --> K["Advance to next state"]
```

Binding and validation errors may both appear in a view's error section, yet their causes and fixes differ. Users must adjust input syntax/format when binding fails; they must change values to satisfy rules when validation fails.

## 5. Displaying Errors on the Right Field with the Right Cause

A helpful error tells the user:

- Which field has a problem.
- Which value or rule failed.
- How to fix the input.
- Whether they can continue or must retry.

A message like "Invalid data" is usually too vague. For a binding error, display "Number of guests must be a whole number." For a validation error, display "Number of guests must be between 1 and 8." Both concern the same field, yet give different guidance.

In Spring Web Flow, `MessageContext` manages flow messages. `MessageBuilder` lets you specify severity, source, code, and default text. `source` should match the field name used by the view so the UI can render errors beside the input. `code` decouples text from Java code to support message bundles and localization.

Example message code structure:

| Illustrative code | Message |
| --- | --- |
| `typeMismatch.booking.numberOfGuests` | Number of guests must be an integer |
| `booking.guests.minimum` | Number of guests must be at least 1 |
| `booking.guests.maximum` | Number of guests must not exceed the limit |
| `booking.dateOrder` | Check-out date must be after check-in date |

Actual message codes depend on your message resolver configuration and application conventions. Never hard-depend on a code unverified in your configuration. Inspect the exact message codes produced by the framework on binding errors and define your message bundles accordingly.

When rendering the form, preserve entered valid values and place errors beside their corresponding fields. For unconvertible input, the typed model property cannot hold the raw string. Configure your binding/view layer to redisplay the submitted string alongside the conversion error rather than displaying a default value that leaves users confused about what happened.

## 6. Distinguishing Binding vs. Validation Errors in Practice

Consider a booking form with `numberOfGuests`, `checkIn`, and `checkOut`.

**Scenario A: user enters "three" for number of guests.**

- Request carries string `"three"`.
- Binder cannot convert this string into an `Integer`.
- A binding error is recorded for field `numberOfGuests`.
- Validator cannot accurately check guest-count bounds on an unbound value.
- The view state re-renders with a message asking for a number.

**Scenario B: user enters 0 guests.**

- Binder converts `"0"` to integer `0`.
- Binding succeeds.
- Validator detects guest count is below the minimum limit.
- A validation error attaches to field `numberOfGuests`.
- Flow keeps the user on the view state to fix it.

**Scenario C: user enters validly formatted dates, yet check-out precedes check-in.**

- Both strings convert to `LocalDate`.
- Binding succeeds.
- Validator compares the two dates and detects the ordering rule failure.
- Error attaches to `checkOut` or an appropriate message area.

**Scenario D: user enters a malformed date and 0 guests.**

- Date binding fails; guest count may bind cleanly.
- Application should display the date binding error.
- Validator must not compare dates when either value lacks a valid typed value.
- Depending on integration, validation may not run once binding errors exist; even so, validators should check for `null` safely so they do not emit noisy secondary errors.

These four scenarios show why you should not handle every error with a single "form invalid" message. Knowing whether an error arose during conversion or rule evaluation leads to the right fix.

## 7. Controlling Transitions and Avoiding Bypassed Validation

The submit transition is a key boundary: advance to confirmation or completion only when data satisfies requirements. On transitions needing validation, set `validate="true"` explicitly and verify the validator is actually invoked. For transitions that merely go back or cancel, decide whether validation runs based on business policy.

For example, when the user is on the booking entry form:

```xml
<view-state id="enterBookingDetails" model="booking">
    <binder>
        <binding property="numberOfGuests"/>
        <binding property="checkIn"/>
        <binding property="checkOut"/>
    </binder>

    <transition on="submit" to="review" validate="true"/>
    <transition on="cancel" to="cancelled" validate="false"/>
</view-state>
```

In this example, `submit` requires data validation before moving to `review`; `cancel` lets the user leave the form without forcing them to fix half-entered fields. Verify the exact behavior of your configuration and Web Flow version, especially when transitions carry actions or custom validators.

Do not disable validation on a transition that creates official records or triggers side effects. If a transition runs multiple actions, ensure data-writing or service-calling actions execute only after required conditions pass. Above all, never treat form validation as the sole safeguard: business services must still enforce key invariants server-side at write time.

## 8. Binding and Validation Errors in Subflows

Subflows typically have their own forms and models. When a parent flow calls a subflow, inputs pass into the child flow; the user fills forms inside the child's view states; upon completion, outputs return to the parent flow.

Example: a `checkout` flow invokes an `address` subflow. The subflow holds an `addressForm` model and address fields. Binding errors in `address`'s view state must be handled in that view state. Address-rule validation errors are also displayed inside the child flow. Only when the address satisfies requirements and the subflow finishes via a success end state do outputs return to the parent flow.

Keep boundaries clear:

- Subflow inputs are initialization data from the parent flow, not validated form input.
- Binding errors belong to a view state's submit pass inside the child flow.
- Validation errors check the child flow's model against address rules.
- Outputs should return only data the parent flow is permitted to receive after the matching end outcome.
- The parent flow must still validate its own business rules before confirming the order.

For example, a subflow confirming a valid postal code does not mean the entire order is valid. The parent flow may still need to check shipping fees, regional restrictions, or inventory before proceeding.

## 9. Testing Each Error Kind Separately

A good test suite distinguishes binding failures from validation failures rather than merely asserting that the page shows some message.

| Test case | Submitted data | What to verify |
| --- | --- | --- |
| Invalid numeric type | `numberOfGuests=abc` | Binding error appears on the exact field; validator produces no spurious secondary errors from invalid input |
| Malformed date | `checkIn=not-a-date` | Conversion error is recorded and view re-renders |
| Below minimum | `numberOfGuests=0` | Binding succeeds; minimum-rule validation error appears |
| Above maximum | `numberOfGuests=99` | Binding succeeds; maximum-rule validation error appears |
| Inverted dates | `checkIn=2026-12-20`, `checkOut=2026-12-18` | Binding succeeds; cross-field error attaches properly |
| All data valid | Valid guest count and dates | Validator adds no errors; transition moves to next state |
| Missing required parameter | Omit a field marked required in binder | Binding reports missing input per configuration |
| Disallowed field | Inject extra parameter like `price` or `approved` | Sensitive value is not written into the model |
| Cancel while form invalid | Send `cancel` event | Flow follows cancel branch per policy without forcing form fixes |
| Error inside subflow | Submit invalid data in address form | Child flow keeps user on its view; parent flow receives no success output |

Besides unit testing validators, test flows via real events to verify binding, validation, and transition order. For conversion, test both valid and invalid formats against your application's `ConversionService`/formatters. In the UI, confirm messages attach to the right fields, preserve valid entered data, and never leak internal exception details.

## 10. Root-Cause Workflow When a Form Fails to Transition

When a user submits and remains on the same screen, check in order:

1. Confirm the request sends the exact event and field names expected by the view state.
2. Verify the model named in the view state exists and has the expected type.
3. Check whether the binder allows binding the submitted properties.
4. Inspect the conversion service/formatters and per-field binding errors.
5. If binding succeeded, confirm the transition enables validation and the validator runs.
6. Inspect messages in `MessageContext`, including source, code, and severity.
7. Check whether the validator raised cross-field errors or a service check failed.
8. If no errors exist, inspect transition targets, guards, actions, and exceptions during state transition.

Tracing in this order avoids editing a validator when the true culprit is a converter, or altering a binder when values bound cleanly yet broke a business rule.

## 11. Form Design Checklist

- [ ] View state declares the right `model` for the form.
- [ ] Binder permits only properties users are authorized to modify.
- [ ] Data types have converters/formatters matching form formats.
- [ ] Binding errors and validation errors have distinct, clear messages.
- [ ] Validators check rules only on validly typed data and handle `null` safely.
- [ ] Errors attach to the matching field or message area.
- [ ] Submit transition advances only after binding and validation pass.
- [ ] Cancel/back transitions define clear validation policies.
- [ ] Subflows handle errors within their own forms and return outputs only on valid outcomes.
- [ ] Business services still enforce key invariants before saving or triggering side effects.

## 12. Practice Exercise

Build a booking-details view state with fields `numberOfGuests`, `checkIn`, `checkOut`, and a `submit` transition to `review`.

1. Declare a Java model with `Integer` for guest count and `LocalDate` for the two dates.
2. Configure a binder allowing those three bindable properties.
3. Submit `"abc"` for `numberOfGuests` and observe the binding error.
4. Submit `0` and prove binding succeeds while validation fails.
5. Submit two validly formatted yet inverted dates to trigger a cross-field validation error.
6. Submit a valid dataset and verify the flow advances to `review`.
7. Submit the `cancel` event while the form has errors and verify the cancel branch per your policy.
8. Add a test for a non-bindable field to ensure users cannot alter price or approval status via requests.

**Completion criteria:** learners accurately classify conversion errors versus data-rule errors; explain why binding precedes validation; produce messages attached to the right fields; and demonstrate that transitions reach the review step only when data has bound and passed required rules.

## Conclusion

Binding converts request payloads into typed model values; validation verifies the meaning and correctness of those values. In Spring Web Flow, configure models and binders on view states, control type conversion, run validators on the appropriate transitions, and render messages beside the right fields. Distinguishing these two error types keeps forms easy to correct, ensures flows transition only on valid data, and keeps subflow outputs aligned with business boundaries.
