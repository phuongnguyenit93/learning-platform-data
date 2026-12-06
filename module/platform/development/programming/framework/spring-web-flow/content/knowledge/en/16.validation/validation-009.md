# Cross-Field and Multi-Step Validation Conditions

Spring Web Flow models multi-step web journeys using flows, states, events, and transitions. In a process like booking, users might enter check-in and check-out dates on the first step, guest counts on the next step, and review contact info before confirming. Each individual field may be valid while the combination of inputs is still invalid. For example, check-out date must follow check-in date; the number of children cannot exceed total guests; or shipping details on a later step must match the country chosen on an earlier step.

Rules depending on multiple fields are called **cross-field conditions**. When data is collected across multiple `view-state`s, the application must also validate conditions spanning multiple steps. To handle this cleanly, maintain a shared data model across the flow, validate after binding at each step, revalidate overall invariants before confirmation, and check mutable business conditions at write time.

## 1. Distinguishing types of validation conditions

Not every rule belongs in the same place. Classify rules before designing validators:

| Condition type | Example | Appropriate timing |
|---|---|---|
| Single-field condition | Valid email format, non-empty name, quantity greater than 0. | Immediately after binding data for the step entering that field. |
| Single-step cross-field condition | Check-out after check-in; confirmation password matches password; at least email or phone provided. | After binding the entire `view-state` form. |
| Multi-step cross-field condition | Total guests matches selected bed count; shipping country matches tax region code entered in another step. | Once all related data is gathered, usually at the review step before confirmation. |
| System-dependent business condition | Room still available, promo code still valid, account limit not exceeded. | At confirmation or in the transaction-executing service, rechecked right before commit. |

Single-field conditions are straightforward to validate and attach directly to that field. Cross-field conditions require visibility into all related values. Business conditions relying on external data can change between form entry and confirmation, so UI-level validation alone cannot guarantee the transaction succeeds.

## 2. Keeping multi-step data within the same flow

To validate across steps, `view-state`s need access to a single data object with a sufficiently long lifecycle. A common pattern is declaring a variable in flow scope and setting it as the model for the `view-state`s.

For example, a booking flow uses a `BookingDraft` object to store dates, guest counts, and contact info:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking" class="com.example.booking.BookingDraft"/>

    <view-state id="enterDates"
                view="booking/dates"
                model="booking">
        <transition on="next" to="enterGuests" validate="true"/>
    </view-state>

    <view-state id="enterGuests"
                view="booking/guests"
                model="booking">
        <transition on="next" to="enterContact" validate="true"/>
    </view-state>

    <view-state id="enterContact"
                view="booking/contact"
                model="booking">
        <transition on="next" to="reviewBooking" validate="true"/>
    </view-state>

    <view-state id="reviewBooking"
                view="booking/review"
                model="booking">
        <transition on="confirm" to="confirmBooking" validate="true"/>
        <transition on="editDates" to="enterDates" validate="false"/>
        <transition on="editGuests" to="enterGuests" validate="false"/>
        <transition on="editContact" to="enterContact" validate="false"/>
    </view-state>

    <action-state id="confirmBooking">
        <evaluate expression="bookingService.confirm(booking)"/>
        <transition on="success" to="bookingConfirmed"/>
    </action-state>

    <end-state id="bookingConfirmed"/>
</flow>
~~~

Variables declared with `var` are bound to flow scope. Because each `view-state` shares the same `booking` model, later steps can read data entered in earlier steps. Thus, a validator on the review screen can validate dates, guest counts, and contact information together.

In real applications, use a form or draft object containing only bindable fields. Never bind directly to an entity holding administrative properties, internal statuses, or sensitive fields. A binder with an explicit property allowlist limits what users can submit:

~~~xml
<view-state id="enterDates"
            view="booking/dates"
            model="booking">
    <binder>
        <binding property="checkInDate"/>
        <binding property="checkOutDate"/>
    </binder>
    <transition on="next" to="enterGuests" validate="true"/>
</view-state>
~~~

Declare only the properties needed for that step's form. Fields omitted from the binder should not be treated as user-updatable through that request.

## 3. Validating cross-field conditions within one view-state

Spring Web Flow supports convention-named validation methods on the model tied to the `view-state`. When validation is enabled for a transition, a method named `validate<ViewStateId>` accepting a `ValidationContext` is invoked to validate the model. For example, for a `view-state` with id `enterDates`, the model can provide `validateEnterDates(ValidationContext context)`.

`ValidationContext` gives access to `MessageContext`. The validator adds errors to the message context; if validation errors exist, the transition halts and the current `view-state` re-renders for the user to correct input.

Example checking that check-out date is after check-in date:

~~~java
import java.time.LocalDate;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.webflow.execution.ValidationContext;

public class BookingDraft {

    private LocalDate checkInDate;
    private LocalDate checkOutDate;

    public void validateEnterDates(ValidationContext context) {
        MessageContext messages = context.getMessageContext();

        if (checkInDate == null) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkInDate")
                    .code("booking.checkIn.required")
                    .defaultText("Please select a check-in date.")
                    .build());
        }

        if (checkOutDate == null) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkOutDate")
                    .code("booking.checkOut.required")
                    .defaultText("Please select a check-out date.")
                    .build());
        }

        if (checkInDate != null && checkOutDate != null
                && !checkOutDate.isAfter(checkInDate)) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkOutDate")
                    .code("booking.date.range")
                    .defaultText("Check-out date must be after check-in date.")
                    .build());
        }
    }

    // Getters and setters
}
~~~

`source` identifies the field the error belongs to so the view can render the message next to that input. `code` resolves localized text from a message bundle; `defaultText` supplies fallback text. Errors not attached to any specific field can also be added when representing whole-form errors.

In this example, the two missing-date errors are reported separately. The comparison rule runs only when both dates are present, avoiding null errors when evaluating incomplete input. A validation method should never save bookings or invoke payment services; its job is detecting and describing invalid data.

## 4. Validating conditions across multiple steps

Once data has been gathered across multiple `view-state`s, run an overall check at the review step before confirmation. For example, a booking is valid only if:

- Check-in and check-out dates form a valid range.
- There is at least one adult and total guests do not exceed the room type's capacity.
- At least one contact method is provided.
- If the user requested an invoice, tax number and billing country are present and consistent.

A `validateReview` method on the same model can check fields entered in previous steps:

~~~java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.webflow.execution.ValidationContext;

public class BookingDraft {

    private Integer adults;
    private Integer children;
    private Integer roomCapacity;
    private String email;
    private String phone;
    private boolean invoiceRequested;
    private String taxNumber;
    private String billingCountry;

    public void validateReview(ValidationContext context) {
        MessageContext messages = context.getMessageContext();

        int adultCount = adults == null ? 0 : adults;
        int childCount = children == null ? 0 : children;
        int totalGuests = adultCount + childCount;

        if (adultCount < 1) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("adults")
                    .code("booking.adults.minimum")
                    .defaultText("Booking requires at least one adult.")
                    .build());
        }

        if (roomCapacity != null && totalGuests > roomCapacity) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("roomCapacity")
                    .code("booking.guests.capacity")
                    .defaultText("Guest count exceeds the selected room's capacity.")
                    .build());
        }

        boolean hasEmail = email != null && !email.isBlank();
        boolean hasPhone = phone != null && !phone.isBlank();
        if (!hasEmail && !hasPhone) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("contact")
                    .code("booking.contact.required")
                    .defaultText("Please provide an email or phone number.")
                    .build());
        }

        if (invoiceRequested
                && (taxNumber == null || taxNumber.isBlank()
                    || billingCountry == null || billingCountry.isBlank())) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("taxNumber")
                    .code("booking.invoice.details.required")
                    .defaultText("Tax number and billing country are required for an invoice.")
                    .build());
        }
    }

    // Getters and setters
}
~~~

This snippet illustrates rules across a draft collected over multiple steps. In real projects, you can separate the validator from the DTO to avoid overloading the form model with logic. Wherever the validator lives, it must see the full draft data and push errors into the flow's message context.

The review `view-state` can enable validation when the user confirms:

~~~xml
<view-state id="reviewBooking"
            view="booking/review"
            model="booking">
    <transition on="confirm" to="confirmBooking" validate="true"/>
</view-state>
~~~

When the user submits `confirm`, Spring Web Flow binds allowed data, invokes validation for the `view-state`, and executes the transition only if no errors exist. If multi-step conditions fail, the user stays on the review screen and can return to the relevant step to fix them.

## 5. Distinguishing view-state validation from final business validation

Validation at `view-state` suits rules determined by user-entered data. However, some conditions depend on time-varying data or require querying other systems:

- A room may have been booked by someone else after the user opened the form.
- A promo code may have expired before confirmation.
- Credit limits or balances may have changed due to another transaction.
- An account may have been locked between two requests.

These conditions must be rechecked in the business service right before persisting. Never rely on an earlier step's validation result as proof that external data still holds.

For instance, the booking confirmation service must verify capacity and room availability inside an appropriate transaction before saving the reservation. If multiple users try to book the same room concurrently, the database needs constraints or locking to prevent two transactions from claiming the same resource.

Overall flow:

~~~text
Enter step 1 data
       |
       v
Validate step 1 fields and cross-field rules
       |
       v
Enter step 2 data
       |
       v
Validate step 2 fields and cross-field rules
       |
       v
Review full draft
       |
       v
Validate cross-step conditions
       |
       v
Service business confirmation
       |
       +---- valid, commit transaction ----> Completed
       |
       +---- data changed -----------------> Report error / re-select
~~~

Separating these two validation layers gives early feedback to users while preserving backend correctness. Flow validation supports UX and navigation; services and the database protect business invariants under concurrent requests or changing state.

## 6. Returning errors on the right field and step

When a cross-field rule fails, messages must point out which data needs editing. If an error involves two fields, attach it to the field that should change or use a general error at the top of the form.

Examples:

| Rule | Suggested error location |
|---|---|
| Check-out not after check-in | Check-out date field |
| Confirmation password mismatch | Confirmation password field |
| Missing both email and phone | Contact details area or both fields |
| Total guests exceeds capacity | Guest count area and room selection |
| Tax number mismatches country | Invoice details area |

In the message context, `source` is the property name the view uses to display errors. For global errors, pick a dedicated source for general alerts or use the view's supported global message rendering. Never attach an error to an unrelated field just to make a message appear.

If an error is detected on the review screen yet requires editing an earlier step, tell the user which step has the problem and provide an action to jump back there. Do not wipe the entire draft when validation fails. Once the user edits the data, re-run affected rules because changing one field can invalidate earlier checks.

## 7. Validation groups and per-step rules

A draft can hold many fields while each `view-state` edits only a subset. Validators need to separate per-step rules from overall rules:

- The dates step checks presence and chronological order.
- The guests step checks guest counts and chosen capacity.
- The contact step checks at least one contact channel and valid formatting.
- The review step checks combined invariants across the entire draft.

When using Spring Validator or Bean Validation, you can organize step-based validation groups or invoke specialized validators. Ensure the application configuration actually calls the right group at each transition; never assume annotations run automatically just because a model is attached to a `view-state`.

A controllable way to structure code is splitting validators:

~~~java
public interface BookingStepValidator {
    void validate(BookingDraft draft, MessageContext messages);
}

public class DateStepValidator implements BookingStepValidator {
    @Override
    public void validate(BookingDraft draft, MessageContext messages) {
        // Validate check-in, check-out, and date order
    }
}

public class ReviewValidator implements BookingStepValidator {
    @Override
    public void validate(BookingDraft draft, MessageContext messages) {
        // Validate conditions requiring data from multiple steps
    }
}
~~~

This is an illustrative code structure. You can invoke these validators from `view-state` validation methods or from a dedicated validation action. What matters is that each step runs only relevant rules, while overall invariants are validated once all required data is present.

## 8. Handling data changes after validation

Validation is not a permanent stamp of approval for a draft. When a user goes back to adjust guest counts, switch room types, or change dates, dependent values can become invalid:

- Total price changes when guest counts or dates change.
- Capacity may no longer fit a newly chosen room type.
- Promo codes may no longer apply to the new date range.
- Invoice details may need rechecking when switching countries.

Never keep a boolean flag like `validated=true` and skip checks after edits. If caching expensive checks, bind cached results to a version or fingerprint of the validated fields and invalidate them whenever related fields change.

Derived values such as totals, taxes, discounts, and promo eligibility should be recalculated on the backend. Never trust totals submitted by the browser. Before confirming, the service must recompute from authoritative data and verify relevant rules.

## 9. Common design mistakes

### Validating individual fields while ignoring combinations

Individually valid check-in and check-out dates can still form an invalid range. Place comparison rules in a validator that can inspect both values together.

### Using independent objects per step and losing data

If data needed on the final step is not kept in flow scope or an appropriate store, the overall validator lacks inputs. Use a shared draft or explicitly map data from each step into the combined object.

### Validating only on the first step

Users can go back and edit inputs, requests can replay, and system state can change. Revalidate conditions affected by changed data and recheck business rules at commit time.

### Relying solely on browser-side JavaScript

Client-side validation is helpful for instant feedback yet can be bypassed. Every important rule must be rechecked on the server.

### Attaching errors to the wrong field

Vague global messages make it hard for users to fix mistakes. Use proper `source` values for field-level errors and a global area for form-wide errors.

### Saving data before validating everything

If you persist or trigger side effects mid-workflow, a validation failure on a later step can leave incomplete data behind. Keep the draft in the flow and perform the final write only after required conditions pass; if business rules require temporary resource holds, enforce expiration and release mechanisms.

### Keeping stale validation results after form edits

Changing one field can invalidate earlier checks. Re-run related validators and recompute dependent values.

## 10. Testing cross-field and multi-step conditions

Tests should span model validators, flow transitions, and business services. Scenarios to include:

1. **Valid cross-field condition.** Check-out after check-in; flow advances to the next step.
2. **Invalid cross-field condition.** Check-out equal to or before check-in; flow stays on the `view-state` with the message attached to the right field.
3. **Data across multiple steps.** Enter dates on step one, guest counts on step two; the review validator reads both.
4. **Editing earlier-step data.** Go back to change room type or dates; dependent rules re-run.
5. **Partially missing data.** Validator does not throw `NullPointerException` and returns clear errors.
6. **Global errors.** Multi-field conditions appear in the general alert area or appropriate field.
7. **Tampered requests.** Bypass client-side validation or send invalid payloads directly; server still rejects.
8. **Changed system state.** Room sells out after the review step; confirmation service rejects safely and the flow presents recovery options.
9. **Concurrent requests.** Two flows confirm the same resource simultaneously; only one transaction commits per business rules.
10. **No side effects on validation failure.** No order, payment, or success notification is created before required conditions pass.

In flow integration tests, inspect the active state, emitted events, message context, and draft data after every transition. At the service level, test transactions and database constraints to confirm rules hold under concurrent requests.

## 11. Workflow for designing validators in a multi-step flow

When building a flow with multiple forms, follow this sequence:

1. List all fields and map which step collects each one.
2. Document single-field rules, single-step cross-field rules, and multi-step cross-field rules.
3. Create a flow-scoped draft storing data needed across the journey.
4. Restrict binding per `view-state` so users update only allowed properties.
5. Write `view-state` validators using `MessageContext` to attach errors to fields or global alerts.
6. Add a review step and validate overall invariants once all data is collected.
7. Place mutable business checks in the service right before persistence.
8. Commit and trigger side effects only after required validation passes; use transactions and recovery mechanisms across multi-system operations.
9. Test happy paths, invalid paths, backward edits, tampered requests, and concurrent requests.

## 12. Takeaways

Cross-field conditions require visibility into all related fields. Multi-step conditions require a draft whose lifecycle spans the entered data, typically flow scope. In Spring Web Flow, `view-state`-named validation methods can use `ValidationContext` and `MessageContext` to produce clearly sourced errors; when errors exist, transitions halt so users can fix inputs.

Validate rules at entry steps for fast feedback, validate holistically on the review screen, and recheck mutable business rules inside the service right before commit. Combining binding restrictions, accurate field messages, recalculation of derived data, and multi-branch testing keeps multi-step flows consistent even when users go back to edit or system state changes mid-journey.
