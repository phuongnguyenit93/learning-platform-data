# `validate` Methods by `view-state` Name on the Model

## Lesson Objectives

In Spring Web Flow, a `view-state` can bind to a model to accept form data, convert types, and validate inputs before the flow advances. When a model is edited across multiple screens, each screen typically allows editing **a subset of properties** and has **its own validation rules**.

Spring Web Flow supports a convenient convention: placing validation methods directly on the model, named after the `view-state` ID. For example, the `enterBookingDetails` state can automatically invoke:

```java
public void validateEnterBookingDetails(ValidationContext context)
```

This lesson explains the naming convention, method signature, invocation timing, and how errors are sent back to the view. After studying it, you will be able to:

- Map a `view-state id` to the exact `validate...` method name.
- Write validation for a step without calling it manually in XML.
- Add field-level or general errors via `MessageContext` and `MessageBuilder`.
- Separate validation per screen in a multi-step flow.
- Distinguish model `validate` methods from external validator beans and Bean Validation.
- Control skipping validation with `validate="false"` and distinguish it from `bind="false"`.
- Test paths when data is valid, invalid, fails conversion, or when the user navigates back.

## 1. Why should validation be tied to each `view-state`?

Suppose a hotel booking flow has three screens:

1. **Booking details**: check-in date and check-out date.
2. **Guest details**: name, email, and phone number.
3. **Review**: summary for the user to confirm.

A single `booking` model can hold all the data, while each screen edits only one group of properties:

| `view-state` | Properties entered | Appropriate rules |
| --- | --- | --- |
| `enterBookingDetails` | `checkinDate`, `checkoutDate` | Check-in date must be in the future; check-out date must be after check-in date |
| `enterGuestDetails` | `guestName`, `guestEmail`, `phone` | Name required; valid email format; phone number matching application rules |
| `reviewBooking` | Usually read-only | Re-display info; no form validation needed if no model is bound |

If you lump every rule into one general `validate()` method, users could be asked to fill in an email while they are still on the date-selection step. State-named validation lets you **validate only the data belonging to the current screen**, matching the order of the journey.

```mermaid
flowchart TD
    A["view-state: enterBookingDetails"] --> B["Bind check-in/check-out dates"]
    B --> C["validateEnterBookingDetails(context)"]
    C -->|"Valid"| D["enterGuestDetails"]
    C -->|"Errors"| A
    D --> E["Bind name/email/phone"]
    E --> F["validateEnterGuestDetails(context)"]
    F -->|"Valid"| G["reviewBooking"]
    F -->|"Errors"| D
    G --> H["Confirm and run business processing"]
```

## 2. Naming convention: `validate` + `view-state` ID

Suppose the flow declares:

```xml
<view-state id="enterBookingDetails" model="booking">
    <transition on="proceed" to="enterGuestDetails" />
</view-state>
```

Spring Web Flow looks up the validation method by convention:

```text
view-state id: enterBookingDetails
method name:   validateEnterBookingDetails
```

General pattern:

```text
validate${StateId}
```

Where `${StateId}` is the ID of the `view-state` being validated. Examples:

| ID in XML | Method name on model |
| --- | --- |
| `enterBookingDetails` | `validateEnterBookingDetails(...)` |
| `enterGuestDetails` | `validateEnterGuestDetails(...)` |
| `reviewBooking` | `validateReviewBooking(...)` |
| `confirmAddress` | `validateConfirmAddress(...)` |
| `editProfile` | `validateEditProfile(...)` |

**Use camelCase IDs** such as `enterBookingDetails` or `editProfile`. A Java method name must be a valid identifier; do not use hyphenated state IDs and assume Web Flow will convert them to camelCase.

### Required conditions

1. The `view-state` must declare `model`, for example `model="booking"`.
2. The model expression must point to an object accessible in flow scope, such as `flowScope.booking`.
3. The model must define a **public** method matching the state ID convention.
4. The standard model-method signature returns `void` and takes one `ValidationContext` parameter.
5. Validation runs during the `view-state` postback lifecycle when a transition processes an event, unless validation is disabled for that transition.

The method does not need to be called with `<evaluate>` in XML. Name-based discovery is an **automatic convention** of Web Flow.

## 3. Signature of the validate method on the model

Minimal example:

```java
import java.time.LocalDate;
import org.springframework.binding.validation.ValidationContext;
import org.springframework.binding.message.MessageContext;
import org.springframework.binding.message.MessageBuilder;

public class Booking {
    private LocalDate checkinDate;
    private LocalDate checkoutDate;

    public void validateEnterBookingDetails(ValidationContext context) {
        MessageContext messages = context.getMessageContext();

        if (checkinDate == null) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkinDate")
                    .defaultText("Please select a check-in date")
                    .build());
        }

        if (checkoutDate == null) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkoutDate")
                    .defaultText("Please select a check-out date")
                    .build());
        }
    }
}
```

Here:

- `Booking` is the model object edited by the `view-state`.
- `ValidationContext` is passed by Web Flow when invoking the method.
- `context.getMessageContext()` retrieves the destination for validation messages.
- `.error()` creates an error message.
- `.source("checkinDate")` attaches the error to the matching model property so the view can display it near the input field.
- `.defaultText(...)` provides default text when not using a message code.
- `.build()` creates the message added to `MessageContext`.

The imports in this example use Spring Web Flow 3.x APIs:

```java
org.springframework.binding.validation.ValidationContext
org.springframework.binding.message.MessageContext
org.springframework.binding.message.MessageBuilder
```

Do not confuse `ValidationContext` with `jakarta.validation.Validator` or `org.springframework.validation.Errors`. They belong to different validation mechanisms, even though they can coexist in the same application.

## 4. Complete example: validating check-in and check-out dates

### 4.1. Model with a state-ID method

```java
import java.io.Serializable;
import java.time.LocalDate;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.binding.validation.ValidationContext;

public class Booking implements Serializable {
    private static final long serialVersionUID = 1L;

    private LocalDate checkinDate;
    private LocalDate checkoutDate;

    public LocalDate getCheckinDate() {
        return checkinDate;
    }

    public void setCheckinDate(LocalDate checkinDate) {
        this.checkinDate = checkinDate;
    }

    public LocalDate getCheckoutDate() {
        return checkoutDate;
    }

    public void setCheckoutDate(LocalDate checkoutDate) {
        this.checkoutDate = checkoutDate;
    }

    public void validateEnterBookingDetails(ValidationContext context) {
        MessageContext messages = context.getMessageContext();
        LocalDate today = LocalDate.now();

        if (checkinDate == null) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkinDate")
                    .defaultText("Check-in date is required")
                    .build());
        } else if (!checkinDate.isAfter(today)) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkinDate")
                    .defaultText("Check-in date must be after today")
                    .build());
        }

        if (checkoutDate == null) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkoutDate")
                    .defaultText("Check-out date is required")
                    .build());
        } else if (checkinDate != null
                && !checkoutDate.isAfter(checkinDate)) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkoutDate")
                    .defaultText("Check-out date must be after check-in date")
                    .build());
        }
    }
}
```

Checks explicitly guard against `null`, because users can submit a form with missing fields. Do not call `checkinDate.isBefore(...)` before checking whether `checkinDate` is present; otherwise validation may throw a `NullPointerException` instead of producing a clear message.

Using `LocalDate.now()` is just a simple example. In a real system, consider business time zones, the hotel's local date, cutoff times, and check-in/check-out policies. Rules depending on databases or dynamic policies may belong in a dedicated validator or service.

### 4.2. Flow XML triggering the method automatically

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="bookingDraftFactory.newBooking()"
                  result="flowScope.booking" />
    </on-start>

    <view-state id="enterBookingDetails"
                view="booking/details"
                model="booking">
        <binder>
            <binding property="checkinDate" required="true" />
            <binding property="checkoutDate" required="true" />
        </binder>
        <transition on="proceed" to="enterGuestDetails" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="enterGuestDetails"
                view="booking/guest"
                model="booking">
        <transition on="review" to="reviewBooking" />
        <transition on="back" to="enterBookingDetails"
                    validate="false" />
    </view-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="revise" to="enterBookingDetails" bind="false" />
        <transition on="confirm" to="persistBooking" bind="false" />
    </view-state>

    <action-state id="persistBooking">
        <evaluate expression="bookingService.confirm(booking)" />
        <transition on="success" to="bookingConfirmed" />
    </action-state>

    <end-state id="bookingConfirmed" />
    <end-state id="cancelled" />
</flow>
```

`bookingDraftFactory` and `bookingService` are application-provided Spring beans; `booking/ details`, `booking/guest`, and `booking/review` are logical views configured in the resolver. The XML focuses on model binding and validation; a real flow needs guest-detail validation, save-error branches, and business checks before confirming.

When the `proceed` event occurs at `enterBookingDetails`, Web Flow:

1. Extracts form parameters and binds them into `booking`.
2. Converts data types using the configured conversion service.
3. Calls `validateEnterBookingDetails(ValidationContext)` if validation is enabled.
4. If no validation errors exist, proceeds with the transition to `enterGuestDetails`.
5. If errors exist, keeps the flow on the current state and re-renders the view so the user can fix them.

No line of XML directly calls `booking.validateEnterBookingDetails(...)`: Web Flow resolves the method from **the ID `enterBookingDetails` and the model `booking`**.

### 4.3. Splitting validation per step

A model can have multiple methods:

```java
public void validateEnterBookingDetails(ValidationContext context) {
    // Check checkinDate and checkoutDate.
}

public void validateEnterGuestDetails(ValidationContext context) {
    MessageContext messages = context.getMessageContext();

    if (guestName == null || guestName.isBlank()) {
        messages.addMessage(new MessageBuilder()
                .error()
                .source("guestName")
                .defaultText("Please enter guest name")
                .build());
    }

    if (guestEmail == null || !isValidEmail(guestEmail)) {
        messages.addMessage(new MessageBuilder()
                .error()
                .source("guestEmail")
                .defaultText("Invalid email address")
                .build());
    }
}
```

These two methods belong to the same model; `guestName`, `guestEmail`, and `isValidEmail(...)` must be declared/implemented on the class. When the `enterGuestDetails` state processes an event, Web Flow looks for `validateEnterGuestDetails(...)` and does not call the date-step method.

This is helpful when one model is edited across several view-states: each method validates only the data that must be valid to move past that step.

## 5. When does validation run?

For a `view-state` declaring `model`, Web Flow performs binding and validation during the **postback lifecycle** when receiving an event from the view.

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Spring Web Flow
    participant M as Model
    B->>W: POST event proceed + form fields
    W->>M: Bind request data
    W->>M: validateEnterBookingDetails(context)
    M-->>W: Record errors in MessageContext (if any)
    alt No errors
        W->>W: Execute proceed transition
        W-->>B: Render next view-state
    else Has errors
        W->>W: Stay in current state
        W-->>B: Re-render form with messages
    end
```

### Binding happens before validation

This ordering is crucial:

| Stage | Example | Error type |
| --- | --- | --- |
| Binding | String `"abc"` submitted for `LocalDate checkinDate` | Type conversion error (`typeMismatch`) |
| Model validation | Date converted to `LocalDate` but lies in the past | Data rule error |
| Transition | Select target state after valid binding and validation | Flow navigation |

If conversion fails, do not expect the `validate` method to "fix" an unparseable input string. Web Flow generates its own binding message, re-renders the view, and skips the transition.

### Validation runs only when a model is attached to the view-state

Example:

```xml
<view-state id="enterBookingDetails" model="booking">
    <transition on="proceed" to="reviewBooking" />
</view-state>
```

`model="booking"` is the link telling Web Flow which object to bind and validate. If a `view-state` only displays data without declaring `model`, do not assume `validateEnterBookingDetails(...)` on an arbitrary object will be called.

## 6. Using `ValidationContext` to create messages

`ValidationContext` exposes `MessageContext` for adding errors along with info about the current event/user.

| Method | Purpose |
| --- | --- |
| `getMessageContext()` | Retrieves where error, warning, and info messages are recorded |
| `getUserEvent()` | Gets the event just submitted by the user, e.g. `proceed` or `saveDraft` |
| `getUserPrincipal()` | Gets the current user's `Principal` if available |
| `getUserValue("property")` | Reads the raw user-submitted value for a bound property |

### 6.1. Attaching an error to a field

```java
messages.addMessage(new MessageBuilder()
        .error()
        .source("guestEmail")
        .defaultText("Invalid email format")
        .build());
```

`source("guestEmail")` must match the model property name so the view can bind the message to the right input field.

### 6.2. Using message codes for multilingual support

```java
messages.addMessage(new MessageBuilder()
        .error()
        .source("checkinDate")
        .code("booking.checkin.notFuture")
        .build());
```

In a message bundle, for example:

```properties
booking.checkin.notFuture=Check-in date must be after today
booking.checkout.afterCheckin=Check-out date must be after check-in date
```

Spring's `MessageSource` resolves message codes by locale. You can provide `defaultText(...)` as fallback text when appropriate.

### 6.3. Field errors and general errors

Field-level errors should set `source` to the property name. For multi-field rules, such as "check-out date must be after check-in date", you can attach the error to `checkoutDate` because the user needs to edit that field. If a message does not belong to a specific field, add it without specifying a source:

```java
messages.addMessage(new MessageBuilder()
        .error()
        .defaultText("Booking information is invalid")
        .build());
```

The view must render both general messages and field-level errors. Writing a message to `MessageContext` does not guarantee the template will display it if the UI lacks the corresponding message area.

## 7. Using the current event to tailor validation

`ValidationContext` provides `getUserEvent()`. You can use it to see which button the user clicked:

```java
public void validateEnterBookingDetails(ValidationContext context) {
    String event = context.getUserEvent();

    if ("saveDraft".equals(event)) {
        // Perform only minimal checks needed to save a draft.
        return;
    }

    // For proceed/confirm, validate all rules for this step.
    validateDates(context.getMessageContext());
}
```

This example assumes the flow has a `saveDraft` event. When requirements differ per event, define clearly which rules are mandatory and which fields may stay blank. Never skip validation just because an event came from a button labeled "Save".

Usually, if an event should not bind or validate current input, declare that explicitly on the transition instead of relying on conditionals inside the model.

## 8. Skipping validation: `validate="false"` vs `bind="false"`

Spring Web Flow lets you control binding/validation per transition.

### `validate="false"`: still binds, skips model validation

```xml
<view-state id="enterBookingDetails" model="booking">
    <transition on="proceed" to="reviewBooking" />
    <transition on="back"
                to="previousStep"
                validate="false" />
</view-state>
```

For the `back` event, form data is still bound into the model, while model validation steps are skipped. This helps when users go back even though the current step's data is incomplete.

### `bind="false"`: skips both binding and validation

```xml
<view-state id="enterBookingDetails" model="booking">
    <transition on="cancel"
                to="bookingCancelled"
                bind="false" />
</view-state>
```

When cancelling, you usually do not want half-entered values pushed into the model. `bind="false"` prevents both binding and validation on that transition.

| Setting | Binding | Validation |
| --- | --- | --- |
| Default | Yes | Yes |
| `validate="false"` | Yes | No |
| `bind="false"` | No | No |

Choose according to user intent:

- **Next/Proceed:** usually needs both binding and validation.
- **Back:** may want to preserve what the user just typed without forcing all fields to pass; consider `validate="false"`.
- **Cancel:** usually does not need to update the model; consider `bind="false"`.

Do not disable validation on `proceed` or `confirm` just to avoid showing errors. Critical rules must still be verified before executing business logic.

## 9. Allow binding only the necessary properties

Without `<binder>`, by default any matching public property on the model may be eligible to receive data from the view. That creates a **mass assignment** risk: users can submit extra fields not shown in the UI.

Example:

```xml
<view-state id="enterBookingDetails"
            model="booking">
    <binder>
        <binding property="checkinDate" required="true" />
        <binding property="checkoutDate" required="true" />
    </binder>
    <transition on="proceed" to="reviewBooking" />
</view-state>
```

Only the two declared properties are bound from the form in this view-state. Fields such as `bookingId`, `customerId`, `approved`, `price`, or `status` must be controlled by the server/service and never left open for clients to overwrite.

A validation method only checks data; **it is not an authorization barrier for binding**. Combine a binder whitelist, an appropriate DTO/model, and authorization checks in the business service.

## 10. Comparing model validate methods, external Validators, and Bean Validation

Spring Web Flow supports several validation approaches. They can work together, each with a distinct role.

| Approach | Where logic lives | How it is discovered | When appropriate |
| --- | --- | --- | --- |
| **Model validate method** | Directly on the model object | `validate${state}(ValidationContext)` | Rules tightly coupled to the model and edit step |
| **External Validator** | Separate Spring bean | Bean named `${model}Validator` with `validate${state}(Model, ValidationContext)` | Separating model from validation logic or injecting dependencies |
| **JSR-303/Jakarta Bean Validation** | Annotations on properties/classes | `@NotNull`, `@Email`, `@Size`, custom constraints | Declarative rules reused across layers |
| **Spring `Validator`** | Bean implementing `org.springframework.validation.Validator` | `supports(...)` and `validate(..., Errors)` | Integrating existing Spring validators |

### 10.1. Model validate method

```java
public class Booking {
    public void validateEnterBookingDetails(ValidationContext context) {
        // Web Flow finds the method by state ID directly on the model.
    }
}
```

You do not need to register `Booking` as a validator bean just to use this convention; the object used as the model is where Web Flow searches for the method.

### 10.2. External Validator bean

If you prefer keeping validation logic outside the model, create a bean named `${model}Validator`. With `model="booking"`, the convention name is `bookingValidator`:

```java
import org.springframework.stereotype.Component;
import org.springframework.binding.validation.ValidationContext;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

@Component
public class BookingValidator {

    public void validateEnterBookingDetails(
            Booking booking,
            ValidationContext context) {

        MessageContext messages = context.getMessageContext();
        if (booking.getCheckinDate() != null
                && booking.getCheckoutDate() != null
                && !booking.getCheckoutDate()
                        .isAfter(booking.getCheckinDate())) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkoutDate")
                    .defaultText("Check-out date must be after check-in date")
                    .build());
        }
    }
}
```

Web Flow automatically discovers the validator bean by naming convention. An external validator method takes the model as a parameter before `ValidationContext`, unlike a method directly on the model.

An external validator can also accept `org.springframework.validation.Errors` when integrating existing Spring Validators.

### 10.3. Default `validate(...)` method in an external Validator

An external validator can define:

```java
public void validate(Booking booking, ValidationContext context) {
    // Common rules running every time the Booking model is validated.
}
```

The default `validate(...)` method is not tied to a single state. If the same bean defines both a state-specific method and `validate(...)`, Web Flow calls the state-specific method first, then the default method.

This is useful for shared rules, but avoid repeating the same check in both places so duplicate messages are not produced.

### 10.4. Bean Validation (Jakarta Validation)

Rules can be declared on the model:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public class GuestDetails {
    @NotBlank
    @Size(max = 100)
    private String guestName;

    @NotBlank
    @Email
    private String guestEmail;

    @NotNull
    private Long sessionId;

    // Getters/setters
}
```

To make Web Flow use `LocalValidatorFactoryBean`, configure `flow-builder-services`:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <!-- Register application flow locations -->
</webflow:flow-registry>

<webflow:flow-builder-services id="flowBuilderServices"
                               validator="validator" />

<bean id="validator"
      class="org.springframework.validation.beanvalidation.LocalValidatorFactoryBean" />
```

Once configured, the validator runs on the model after data binding. Bean Validation **does not exclude** Web Flow convention validation; both mechanisms can participate. In multi-step forms, validation groups and `validation-hints` restrict which constraint groups run at each step.

Example:

```xml
<view-state id="enterGuestDetails"
            model="guestDetails"
            validation-hints="'GuestStep'">
    <transition on="proceed" to="reviewBooking" />
</view-state>
```

`GuestStep` must be a validation group defined on the model or resolved via `ValidationHintResolver`. Do not write a group name in XML and forget to define/configure the corresponding group.

## 11. Deciding where to place rules so the model does not bloat

Model validation by convention is handy, but that does not mean every business rule belongs inside the model class.

| Rule type | Recommended placement |
| --- | --- |
| Required fields, length, email format | Bean Validation or model validator |
| Check-out date after check-in date | Model validate method or state-based validator |
| Cross-field consistency within the form | Model validate method or external validator |
| Checking if reservation code exists in database | Service/validator with injected dependency, per architecture |
| Checking user permission on a record | Server-side security/policy service |
| Room availability at Confirm time | Transactional service and database concurrency control |
| Persisting booking, sending payment | Business service with transaction/idempotency |

Form validation aims to give **early feedback to the user**. It does not replace final verification when a service performs a critical action. For instance, a room might be available when the user opens the form yet booked by someone else before Confirm; only the write service can determine whether booking succeeds.

If the model is a DTO in `flowScope`, model validate methods should focus on form data. Avoid placing an `EntityManager`, connection, write service, or side effects inside the DTO just for convenience from validation.

## 12. Common mistakes

### 12.1. Wrong method name

XML:

```xml
<view-state id="enterGuestDetails" model="booking">
```

Yet Java defines:

```java
public void validateGuestDetails(ValidationContext context) {
    // ...
}
```

This name does not follow the state convention. Rename it to:

```java
public void validateEnterGuestDetails(ValidationContext context) {
    // ...
}
```

### 12.2. Forgetting `model` in view-state

If the state does not declare `model="booking"`, Web Flow does not know which model to bind/validate. Verify both the model expression and the scope containing the object.

### 12.3. Confusing model method signature with external validator

Model method:

```java
validateEnterGuestDetails(ValidationContext context)
```

External bean:

```java
validateEnterGuestDetails(Booking booking, ValidationContext context)
```

Do not mix the two signatures. With an external validator, the bean must also be registered under the name matching the model expression.

### 12.4. Using `getMessages()` instead of the current API

With Spring Web Flow 3.x APIs, get the message context using:

```java
MessageContext messages = context.getMessageContext();
```

Do not copy snippets from older versions or mismatched documentation without checking imports and API signatures.

### 12.5. Throwing exceptions on empty data

Validation must check for `null` before calling methods on values. Otherwise users may hit a server error instead of a field-attached message.

### 12.6. Message `source` does not match property name

If the model property is `guestEmail` while the message uses `source("email")`, the view may fail to attach the error to the field. Use the exact model property name bound by the form.

### 12.7. Expecting validation method to handle conversion failures

If a date string cannot parse into `LocalDate`, the error occurs during binding/conversion before model validation. Configure appropriate formatters/converters and message codes; do not use a validation method to re-parse an unbound data type.

### 12.8. Skipping validation on every transition

`validate="false"` is useful for Back, yet placing it on Proceed/Confirm allows the flow to advance with an invalid model. Disable validation only when the event clearly warrants it and subsequent steps handle data safely.

### 12.9. Binder allowing updates to too many fields

Without restricting the binder, unintended public properties can be bound. Declare `<binder>` for allowed editable fields and verify permissions in the service.

### 12.10. Validation accessing the database or causing side effects

Validation may run repeatedly as the user resubmits a form. Never create bookings, deduct inventory, send emails, or write non-repeatable business audit records inside a validate method. For database-dependent checks, use appropriate read queries and still recheck inside the write transaction.

## 13. Testing state-named validate methods

Do not test only calling the Java method manually. Confirm **Web Flow automatically calls the right method** for the declared state ID and model.

| Scenario | Event | Expected outcome |
| --- | --- | --- |
| Valid check-in/check-out dates | `proceed` at `enterBookingDetails` | Validation adds no errors; flow moves to next state |
| Check-in date in the past | `proceed` | Error attached to `checkinDate`; stays in current state |
| Check-out date before check-in date | `proceed` | Error attached to `checkoutDate`; no state change |
| Date left blank | `proceed` | Appropriate required message present |
| Malformed date string | `proceed` | Binding/conversion reports error; do not expect model method to handle it |
| `back` event with `validate="false"` | `back` | Still binds data, skips model validation, returns to previous state |
| `cancel` event with `bind="false"` | `cancel` | Neither binds nor validates incomplete input |
| Another state sharing the model | `review` or another state | Validation method chosen for the matching state ID |
| External validator configured | Postback event | Bean with matching name discovered; method signature matches |
| Bean Validation enabled | Postback event | Constraint annotations applied after binding |
| Different user events | `saveDraft`/`proceed` | `getUserEvent()` returns current event to apply proper logic |

### Testing the model method in isolation

You can unit-test rules by mocking `ValidationContext` and `MessageContext`:

```java
// Illustrative code with Mockito; fixtures and assertions depend on test framework.
ValidationContext context = mock(ValidationContext.class);
MessageContext messages = mock(MessageContext.class);

when(context.getMessageContext()).thenReturn(messages);

Booking booking = new Booking();
booking.setCheckinDate(LocalDate.now().minusDays(1));
booking.setCheckoutDate(LocalDate.now().plusDays(1));

booking.validateEnterBookingDetails(context);

verify(messages).addMessage(any());
```

This is a test outline: import Mockito, build proper fixtures, and assert exact `source`/message codes in your project. You can use `any()` with the parameter type inferred from `addMessage(...)` if you prefer not importing the message type. This unit test verifies **the method's rules**, not that Web Flow invokes it automatically.

### Flow integration testing

In flow tests, make sure to:

1. Start the flow and assert the `enterBookingDetails` state.
2. Send `proceed` with valid dates; assert transition to the next state.
3. Start another execution and submit invalid dates; assert the flow stays on `enterBookingDetails` with an error message.
4. Send `back` with `validate="false"`; assert the transition occurs even with incomplete data.
5. Send `cancel` with `bind="false"`; assert incomplete form data is not bound before ending.
6. Confirm `enterGuestDetails` triggers `validateEnterGuestDetails` rather than calling the previous state's method.

Spring Web Flow provides utilities such as `AbstractXmlFlowExecutionTests` to test flow definitions. Specific APIs depend on version and test setup; beyond asserting states, verify `MessageContext`/binding errors as well.

## 14. Practice exercise

You are building a course enrollment flow:

```text
enterStudentDetails → enterCourseDetails → reviewEnrollment
```

The `EnrollmentDraft` model has:

```text
studentName
studentEmail
courseId
startDate
endDate
```

Requirements:

1. `enterStudentDetails` validates that `studentName` is required and `studentEmail` is properly formatted.
2. `enterCourseDetails` validates that `courseId` exists in the chosen data, `startDate` is not in the past, and `endDate` is after `startDate`.
3. Both states use `model="enrollmentDraft"`.
4. When going back to the previous step, users keep entered data even if the current step's validation is incomplete.
5. On Confirm, the service must check that the course is still open for registration and save the enrollment in a transaction.

**Tasks:**

- Write `validateEnterStudentDetails(ValidationContext)` on the model.
- Write `validateEnterCourseDetails(ValidationContext)` on the model.
- Declare both view-states with `model` and binders allowing only the needed input fields.
- Declare the Back transition with `validate="false"` if you still want data bound; use `bind="false"` if changes should be ignored on that event.
- Identify which conditions belong to form validation and which must be rechecked in the service at commit time.
- Write tests for invalid email, invalid end date, and a course closing registration before Confirm.

**Self-check question:** If `enterCourseDetails` has the right ID yet the Java method is named `validateCourseDetails(...)`, will Web Flow invoke it automatically by convention? Why is checking "course still open for registration" in a validate method still insufficient to guarantee Confirm succeeds?

## 15. Takeaways

- With `view-state id="enterBookingDetails" model="booking"`, Web Flow automatically looks for **`booking.validateEnterBookingDetails(ValidationContext)`** during postback handling when validation is enabled.
- The method name derives from **the state's ID**, not the view template name, transition event, or flow name.
- The method on the model typically follows `public void validate${StateId}(ValidationContext context)`.
- Record errors in `context.getMessageContext()` using `MessageBuilder`; `source(...)` should match the model property name.
- Binding runs before validation. Type conversion errors and required errors can already arise during binding.
- `validate="false"` still allows binding while skipping model validation; `bind="false"` skips both binding and validation.
- Model validate methods can be combined with Bean Validation; an external `${model}Validator` bean separates validation logic into its own class.
- Form validation provides early feedback, while access permissions and critical write conditions must still be verified in the service layer during business execution.

### References

- [Spring Web Flow 3.0.2 Reference Guide — Validating a Model](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#validating-a-model): `validate${state}` convention, model validation, external validators, and `ValidationContext`.
- [Spring Web Flow 3.0.2 Reference Guide — Binding to a Model](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#binding-to-a-model): `model`, binding, and validation in the postback lifecycle.
- [Spring Web Flow 3.0.2 Reference Guide — Suppressing Binding and Validation](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#suppressing-binding): differences between `validate="false"` and `bind="false"`.
- [Spring Web Flow 3.0.1 API — `ValidationContext`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/validation/ValidationContext.html): `getMessageContext`, `getUserEvent`, `getUserPrincipal`, and `getUserValue`.
