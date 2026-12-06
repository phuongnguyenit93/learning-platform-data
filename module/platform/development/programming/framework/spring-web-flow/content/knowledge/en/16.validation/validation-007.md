# ValidationContext, User Events, and Raw User Input in Spring Web Flow

In **Spring Web Flow** (`SPRING_WEB_FLOW`), validation usually occurs when the user submits a form from a `view-state`. A validator needs more than the values currently stored in the model: it needs to know which button the user clicked, who is executing the flow, and what they typed into a specific field. That is why the framework provides **`ValidationContext`**.

`ValidationContext` is the context passed into convention-based validation methods on the model or validator bean. It provides four capabilities: accessing `MessageContext` to record errors, reading the event that triggered validation, getting the current user's `Principal`, and reading the user-entered value for a bound property.

This lesson in the **Data Validation** chapter explains how to use these four APIs in a multi-step booking flow. We will distinguish values held in the model from values freshly entered by the user, use the event to choose the right rule set, use user identity safely, and test validation per action.

## 1. Where does ValidationContext sit in the view-state lifecycle?

A `view-state` can declare a model so Web Flow automatically binds form data and runs validation upon receiving a user event. General flow:

```mermaid
sequenceDiagram
    participant U as User
    participant V as View / form
    participant W as Spring Web Flow
    participant B as Binder and conversion
    participant M as Model
    participant C as ValidationContext
    participant X as Validator

    U->>V: Enter data and click button
    V->>W: Postback + event ID
    W->>B: Bind fields into model
    alt Binding or conversion fails
        B-->>W: Mapping errors
        W-->>V: Re-render view with binding errors
    else Binding succeeds
        B->>M: Update properties
        W->>C: Create ValidationContext for this validation run
        C->>X: Pass context to validator
        X->>C: Read event, principal, user value
        X->>C: Record errors via MessageContext
        alt Has validation errors
            W-->>V: Re-render view with messages
        else No errors
            W->>W: Process event and transition
            W-->>V: Render next state
        end
    end
```

Example flow:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd"
      start-state="editBooking">

    <var name="booking"
         class="com.example.booking.BookingForm" />

    <view-state id="editBooking"
                view="booking/edit"
                model="booking">
        <binder>
            <binding property="guestName" required="true" />
            <binding property="email" required="true" />
            <binding property="couponCode" />
        </binder>

        <transition on="applyCoupon" />
        <transition on="continue" to="reviewBooking" />
        <transition on="saveDraft" to="draftSaved" validate="false" />
        <transition on="cancel" to="bookingCancelled" bind="false" />
    </view-state>

    <view-state id="reviewBooking" view="booking/review" />
    <end-state id="draftSaved" />
    <end-state id="bookingCancelled" />
</flow>
```

Here:

- `model="booking"` instructs Web Flow to bind the form into the `booking` model.
- `applyCoupon` is handled inside the same `view-state`; after processing, the view can re-render.
- `continue` requires validation before moving to the review step.
- `saveDraft` sets `validate="false"`, so binding still occurs while model validation is skipped for this event.
- `cancel` sets `bind="false"`, skipping both binding and validation.

`ValidationContext` is created for a specific validation pass. Never store it in a model field, singleton validator field, or session.

## 2. The four methods of ValidationContext

The `org.springframework.binding.validation.ValidationContext` interface has four methods:

| Method | Return type | Purpose |
| --- | --- | --- |
| `getMessageContext()` | `MessageContext` | Record error messages for the view to display |
| `getUserEvent()` | `String` | Read the user event that triggered validation |
| `getUserPrincipal()` | `Principal` | Get the current user's identity |
| `getUserValue(String property)` | `Object` | Get the user-entered value for a field bound to the property |

Package imports:

```java
import org.springframework.binding.validation.ValidationContext;
import org.springframework.binding.message.MessageContext;
import org.springframework.binding.message.MessageBuilder;

import java.security.Principal;
```

Key reminders:

- `ValidationContext` is an API specific to validation; it is not the flow-wide `RequestContext`.
- `getUserValue` accepts only **bound property names**, not arbitrary button names or parameter names.
- Its return type is `Object`. Do not assume every field returns `String`.
- `getUserEvent` returns the event ID that triggered validation, such as `continue` or `applyCoupon`.
- `getUserPrincipal` provides the current request's `Principal`; it does not replace service-layer authorization checks.

## 3. getUserEvent(): knowing which action the user triggered

A form can have multiple buttons, each representing a distinct intent:

- `applyCoupon`: apply a promo code.
- `continue`: confirm inputs and move forward.
- `saveDraft`: save a draft.
- `cancel`: cancel the workflow.

If all actions invoke the same validation method, the rules to enforce can differ. `getUserEvent()` lets the validator know which event is being processed.

JSP example:

```jsp
<form:form modelAttribute="booking"
           method="post"
           action="${flowExecutionUrl}">

    <form:input path="guestName" />
    <form:input path="email" />
    <form:input path="couponCode" />

    <button type="submit" name="_eventId_applyCoupon" value="1">
        Apply code
    </button>

    <button type="submit" name="_eventId_continue" value="1">
        Continue
    </button>

    <button type="submit" name="_eventId_saveDraft" value="1">
        Save draft
    </button>
</form:form>
```

The event name sent in the request must match the flow transition. When `applyCoupon` triggers validation, `context.getUserEvent()` returns the ID `applyCoupon`. When the user clicks Continue, the corresponding value is `continue`.

Do not compare button display labels such as "Apply code" in Java. Use the stable event ID declared in the flow.

## 4. Event-based validation: each action has its own data contract

One screen can support both partial actions and completion actions. For example:

| Event | Purpose | Appropriate rules |
| --- | --- | --- |
| `applyCoupon` | Validate promo code | Non-empty code, exists, still active |
| `continue` | Advance to review step | Guest name, email, and required fields valid |
| `saveDraft` | Save incomplete progress | May skip model validation with `validate="false"` if policy permits |
| `cancel` | Leave flow | May skip binding and validation with `bind="false"` |

Convention validation method for the state:

```java
public void validateEditBooking(ValidationContext context) {
    String event = context.getUserEvent();
    MessageContext messages = context.getMessageContext();

    if ("applyCoupon".equals(event)) {
        validateCouponInput(context, messages);
        return;
    }

    if ("continue".equals(event)) {
        validateGuestDetails(messages);
        validateCouponIfPresent(messages);
    }
}
```

`validateEditBooking` is called by Web Flow by convention because the `view-state` ID is `editBooking`. The event lets the method pick the right rule set.

Note: `validate="false"` makes Web Flow skip model validation for that transition. Thus the validator is not called to check `saveDraft` in the sample configuration. If minimal validation is required before saving a draft, enforce that rule in the draft-saving action/service or configure validation accordingly.

## 5. getUserValue(property): reading the user input for a bound property

`getUserValue(String property)` returns the value the user entered in the UI field bound to that property. For example:

```java
Object enteredCoupon = context.getUserValue("couponCode");
Object enteredEmail = context.getUserValue("email");
```

This value is useful when inspecting **the input from the current submission**. The model may already have been normalized, converted, or transformed by a setter, whereas the validator needs to know what the user submitted for that field.

For example, `couponCode` is a text input. The validator can inspect the submitted value, normalize whitespace, and validate it:

```java
private void validateCouponInput(
        ValidationContext context,
        MessageContext messages) {

    Object userValue = context.getUserValue("couponCode");

    String code = userValue instanceof String
            ? ((String) userValue).trim()
            : null;

    if (code == null || code.isEmpty()) {
        messages.addMessage(new MessageBuilder()
                .error()
                .source("couponCode")
                .defaultText("Please enter a promo code.")
                .build());
    }
}
```

Points to understand accurately:

- The `property` argument must be a property name in the binder, such as `couponCode`.
- `getUserValue` returns `Object`; the runtime type depends on the field/view and mapping. Text inputs are usually strings, though do not assume that blindly for every component.
- It represents the input for **one bound property**, not the entire HTTP request parameter map or raw request body.
- If the property is not in the binder or the field was not submitted, do not assume you will get the expected value.
- Never treat this value as a trusted source for permissions, prices, payment status, or account identifiers.

### User input value and model value can differ

Suppose the model uppercases promo codes in its setter:

```java
public class BookingForm {
    private String couponCode;

    public String getCouponCode() {
        return couponCode;
    }

    public void setCouponCode(String couponCode) {
        this.couponCode = couponCode == null
                ? null
                : couponCode.trim().toUpperCase();
    }
}
```

If the user types ` spring10 `, after the setter runs the model holds `SPRING10`. `getUserValue("couponCode")` lets the validator inspect the postback input per the mapping context, while `booking.getCouponCode()` reflects the model's current state.

These two values serve two different purposes:

| Source | Question answered |
| --- | --- |
| `booking.getCouponCode()` | What code does the model currently hold after binding/normalization? |
| `context.getUserValue("couponCode")` | What value did the user enter for this field in the current submission? |

Do not invent extra "raw input" fields on the model merely to read what the user entered for a property during validation. At the same time, do not treat `getUserValue` as a byte-for-byte copy of the raw HTTP request; the API exposes the field value as an `Object` per Web Flow's mapping.

## 6. Raw user input does not replace conversion error handling

Suppose the model has an `Integer guestCount` property and the user enters `many`. This is a type conversion error, not a business rule violation.

| Situation | Primary responsible layer |
| --- | --- |
| `guestCount=3` | Binding and conversion parse string into `Integer` |
| `guestCount=many` | Conversion produces a type error |
| `guestCount=0` | Conversion succeeds; validator checks guest count > 0 |
| `guestCount` omitted | Binding handles missing parameter per config and model state |
| Valid `guestCount` exceeding room capacity | Validator/service checks business rule |

Web Flow performs binding before model validation. If binding does not complete successfully, no flow event fires to drive transitions, and the view re-renders so the user can fix the input.

Therefore:

- Use binding/conversion errors and corresponding messages for unparseable inputs.
- Use `ValidationContext` to check model and input rules when validation is invoked.
- Do not assume the validator always runs after a conversion error.
- Do not use `getUserValue` to replace converters or coerce a malformed string into a valid value.

For instance, `guestCount=many` needs a clear conversion error on the field, whereas `guestCount=0` binds cleanly and the validator reports a business rule error.

## 7. getUserPrincipal(): identifying the current user

`getUserPrincipal()` returns the current user's `java.security.Principal`. A validator can use it to select appropriate rules, such as checking whether a booking belongs to the active user.

Example:

```java
private void validateBookingOwner(
        BookingForm booking,
        ValidationContext context,
        MessageContext messages) {

    Principal principal = context.getUserPrincipal();

    if (principal == null) {
        messages.addMessage(new MessageBuilder()
                .error()
                .defaultText("You must sign in to continue.")
                .build());
        return;
    }

    if (!bookingAccessService.canEdit(
            principal.getName(), booking.getBookingId())) {
        messages.addMessage(new MessageBuilder()
                .error()
                .defaultText("You do not have permission to edit this booking.")
                .build());
    }
}
```

`Principal` supplies identity, commonly read via `getName()`. It is not necessarily a Spring Security `Authentication` object and does not automatically expose all roles/authorities.

Access control must be enforced on the server:

- Use a service or configured authorization mechanism to verify ownership.
- Never trust an account ID from a hidden form field as proof of ownership.
- Never rely solely on whether the form displays an Edit button.
- Never skip authorization on the final step just because an earlier validation step checked it; permissions can change between requests.

`ValidationContext` supplies the principal so the validator has user context. It does not replace Spring Security or service-level authorization checks.

## 8. getMessageContext(): recording field-attached and global errors

`getMessageContext()` returns where the validator records messages. Use `MessageBuilder` to build errors:

Field-attached error:

```java
context.getMessageContext().addMessage(
        new MessageBuilder()
                .error()
                .source("email")
                .defaultText("Please enter a valid email address.")
                .build());
```

Global error:

```java
context.getMessageContext().addMessage(
        new MessageBuilder()
                .error()
                .defaultText("Cannot confirm booking with the current information.")
                .build());
```

`source("email")` attaches the message to the property so the view can render it beside the field. Without `source`, the message becomes a form-wide error.

With JSP/Spring form tags:

```jsp
<form:form modelAttribute="booking"
           method="post"
           action="${flowExecutionUrl}">

    <form:input path="email" />
    <form:errors path="email" cssClass="error" />

    <form:errors cssClass="global-error" />

    <button type="submit" name="_eventId_continue" value="1">
        Continue
    </button>
</form:form>
```

With Thymeleaf, JSF, or other view technologies, rendering syntax differs. However, the validator still writes errors into Web Flow's `MessageContext`, and the view adapter renders them according to its own mechanism.

## 9. Complete example: validation varying by button and user input

Model:

```java
package com.example.booking;

public class BookingForm {
    private String guestName;
    private String email;
    private String couponCode;

    public String getGuestName() {
        return guestName;
    }

    public void setGuestName(String guestName) {
        this.guestName = guestName;
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public String getCouponCode() {
        return couponCode;
    }

    public void setCouponCode(String couponCode) {
        this.couponCode = couponCode;
    }
}
```

Validation methods placed inside `BookingForm`:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.binding.validation.ValidationContext;

// Place these methods inside BookingForm declared above.
public void validateEditBooking(ValidationContext context) {
        MessageContext messages = context.getMessageContext();
        String event = context.getUserEvent();

        if ("applyCoupon".equals(event)) {
            validateCoupon(context, messages);
            return;
        }

        if ("continue".equals(event)) {
            validateGuestDetails(messages);
            validateCouponIfProvided(context, messages);
        }
    }

    private void validateCoupon(
            ValidationContext context,
            MessageContext messages) {

        Object entered = context.getUserValue("couponCode");
        String code = entered instanceof String
                ? ((String) entered).trim()
                : null;

        if (code == null || code.isEmpty()) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("couponCode")
                    .defaultText("Please enter a promo code.")
                    .build());
        }
    }

    private void validateGuestDetails(MessageContext messages) {
        if (guestName == null || guestName.trim().isEmpty()) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("guestName")
                    .defaultText("Please enter guest name.")
                    .build());
        }

        if (email == null || !email.contains("@")) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("email")
                    .defaultText("Please enter a valid email.")
                    .build());
        }
    }

    private void validateCouponIfProvided(
            ValidationContext context,
            MessageContext messages) {

        Object entered = context.getUserValue("couponCode");
        String code = entered instanceof String
                ? ((String) entered).trim().toUpperCase()
                : null;

        if (code != null && !code.isEmpty()
                && !code.matches("[A-Z0-9]{4,12}")) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("couponCode")
                    .defaultText("Promo code format is invalid.")
                    .build());
        }
}
```

The methods above use `BookingForm` fields and `ValidationContext`; the snippet only checks code format. When rules need a repository or service like `couponService`, use a separate validator bean instead of injecting dependencies into the model.

Corresponding validator bean version:

```java
import org.springframework.stereotype.Component;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.binding.validation.ValidationContext;

@Component
public class BookingValidator {

    private final CouponService couponService;

    public BookingValidator(CouponService couponService) {
        this.couponService = couponService;
    }

    public void validateEditBooking(
            BookingForm booking,
            ValidationContext context) {

        MessageContext messages = context.getMessageContext();
        String event = context.getUserEvent();

        if ("applyCoupon".equals(event)) {
            Object entered = context.getUserValue("couponCode");
            String code = entered instanceof String
                    ? ((String) entered).trim()
                    : null;

            if (code == null || code.isEmpty()
                    || !couponService.isValid(code)) {
                messages.addMessage(new MessageBuilder()
                        .error()
                        .source("couponCode")
                        .defaultText("Invalid promo code.")
                        .build());
            }
            return;
        }

        if ("continue".equals(event)) {
            if (booking.getGuestName() == null
                    || booking.getGuestName().trim().isEmpty()) {
                messages.addMessage(new MessageBuilder()
                        .error()
                        .source("guestName")
                        .defaultText("Please enter guest name.")
                        .build());
            }

            if (booking.getEmail() == null
                    || !booking.getEmail().contains("@")) {
                messages.addMessage(new MessageBuilder()
                        .error()
                        .source("email")
                        .defaultText("Please enter a valid email.")
                        .build());
            }

            Object entered = context.getUserValue("couponCode");
            String code = entered instanceof String
                    ? ((String) entered).trim()
                    : null;
            if (code != null && !code.isEmpty()
                    && !couponService.isValid(code)) {
                messages.addMessage(new MessageBuilder()
                        .error()
                        .source("couponCode")
                        .defaultText("Invalid promo code.")
                        .build());
            }
        }
    }
}
```

When using a validator bean, the convention bean name for model `booking` is `bookingValidator`. Ensure the state-specific method signature matches the Web Flow version's API.

## 10. State-specific validation and default validation

Convention validation lets you write a method tied to the `view-state` ID:

```java
public void validateEditBooking(ValidationContext context) {
    // Rules specific to the editBooking view-state.
}
```

A validator bean can also declare a default `validate` method not tied to any specific state:

```java
@Component
public class BookingValidator {

    public void validateEditBooking(
            Booking booking, ValidationContext context) {
        // Rules only for the editBooking state.
    }

    public void validate(
            Booking booking, ValidationContext context) {
        // Common rules whenever the Booking model is validated.
    }
}
```

By Web Flow convention:

1. The state-specific method such as `validateEditBooking` runs first.
2. The default `validate` method runs next if declared.
3. If a transition disables validation via `validate="false"`, these convention model validation methods are not called.

This separates screen-specific rules from shared rules. Avoid repeating the same check in both methods so users do not see duplicate messages.

## 11. Distinguishing ValidationContext from RequestContext and currentEvent

These APIs have similar names but different scopes:

| API | Where used | Purpose |
| --- | --- | --- |
| `ValidationContext.getUserEvent()` | Validation method | Event that triggered the validation pass |
| `ValidationContext.getUserValue(property)` | Validation method | Submitted value for a bound property |
| `ValidationContext.getUserPrincipal()` | Validation method | Current user's `Principal` |
| `ValidationContext.getMessageContext()` | Validation method | Record errors/messages |
| `RequestContext.getCurrentEvent()` | Action/flow execution | Current event inside the request context |
| EL `currentEvent` | Flow/view expressions | Access current event via EL |

Do not pass `RequestContext` into a method expecting `ValidationContext` and expect to call `getUserValue`. The two interfaces serve different purposes.

Similarly, `requestParameters` accesses raw request parameters in EL/`RequestContext`; `getUserValue` is the API designed for validators to read input bound to a property in the current binding pass. Prefer using the API matching the scope so code intent stays clear.

## 12. When is ValidationContext not invoked?

Not every request to a `view-state` triggers a model validation pass.

| Scenario | Model binding | Model validation |
| --- | --- | --- |
| Normal event submit, valid binding | Executed | Executed if enabled |
| Transition with `validate="false"` | Still executed | Skipped |
| Transition with `bind="false"` | Skipped | Skipped |
| Request only re-renders view, no user event | No new postback binding | Validation not triggered for an event |
| Binding/conversion fails | Mapping did not finish cleanly | Do not assume business validator still runs; view re-renders with binding errors |

This is critical when debugging: if a breakpoint inside `validateEditBooking` is never hit, check whether the event was actually submitted, whether the transition sets `validate="false"`, and whether binding succeeded.

If the goal is to validate data when saving a draft while the transition uses `validate="false"`, put appropriate checks in the draft-saving action/service. Do not expect `ValidationContext` to run along a branch where validation was explicitly turned off.

## 13. Using principal and user value safely

`ValidationContext` provides user data to support validation, but it does not make user input trustworthy.

**For user values:**

- Read only properties declared for binding.
- Normalize input before comparing against business rules.
- Never use submitted values to determine final prices or payment status.
- Never dump full form inputs to logs; they may contain emails, phone numbers, or personal data.

**For the principal:**

- Check for `null` if the application allows anonymous requests.
- Use the principal to determine identity, then call an authorization service to verify permissions.
- Never accept a client-supplied username as the principal.
- Check permissions at the time a sensitive action runs, not only on an earlier screen.

Validators can produce user-friendly errors. The service and security layers must still protect business invariants even when flows are called with direct forged requests.

## 14. Testing ValidationContext

Test both the validation method and the full `view-state` postback.

### Validator unit tests

Cover cases such as:

| Input/context | Expected outcome |
| --- | --- |
| Event `applyCoupon`, empty coupon | Error attached to `couponCode` |
| Event `applyCoupon`, valid coupon | No coupon error |
| Event `continue`, missing guest name | Error attached to `guestName` |
| Event `continue`, invalid email | Error attached to `email` |
| Principal missing | Do not assume user is logged in |
| Principal lacks permission to edit booking | Authorization service rejects |
| User value is non-String | Validator checks type safely without blind casts |

You can mock/stub `ValidationContext` in unit tests. Illustrative Mockito example:

```java
import static org.mockito.Mockito.mock;
import static org.mockito.Mockito.when;

ValidationContext context = mock(ValidationContext.class);
MessageContext messages = mock(MessageContext.class);

when(context.getUserEvent()).thenReturn("applyCoupon");
when(context.getUserValue("couponCode")).thenReturn("SPRING10");
when(context.getMessageContext()).thenReturn(messages);

bookingValidator.validateEditBooking(booking, context);
```

Check exact constructor names and `MessageContext` creation against your project's dependency versions; tests can mock `MessageContext` instead of building a real implementation when only verifying calls.

### Flow integration testing

A flow test should verify:

1. The flow enters the right `view-state` with the model.
2. The request sends the right event ID.
3. The binder updates declared properties.
4. `ValidationContext` receives the expected event and user value.
5. Errors are recorded in the message context.
6. The flow stays on the `view-state` when validation fails.
7. The flow transitions when data is valid.
8. An event with `validate="false"` binds without invoking the validator.
9. An event with `bind="false"` skips both binding and validation.

Do not assert only that the validator was called once. Verify the **final state, messages, and model data** to prove the full behavior.

## 15. Troubleshooting common issues

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `getUserEvent()` returns unexpected event | Submit button sent wrong event ID or transition uses another name | Check request parameters and `on` |
| `getUserValue("couponCode")` returns null | Property not bound, field omitted, or wrong property name | Check binder, input name, and request payload |
| Validator breakpoint not hit | Validation disabled or binding did not complete | Check `validate`, `bind`, event, and mapping errors |
| Model holds different value than user value | Setter/converter normalized data | Distinguish each value's purpose; do not assume it's a bug |
| Principal is null | Unauthenticated request or security context not integrated | Check security filter chain and request type |
| Principal has a name yet user edits another booking | Checked identity only, not ownership | Call authorization service with principal and resource ID |
| Message not shown in view | View does not render errors or `source` mismatches property | Check error tags/message components |
| Validation runs twice | Rules duplicated in state-specific and default validate | Inspect validation methods and test messages |
| Invalid input type skips validator | Binding/conversion failed before model validation | Handle binding errors and converters separately |

When enabling logs during development:

```properties
logging.level.org.springframework.webflow=DEBUG
logging.level.org.springframework.binding=DEBUG
```

Do not enable logging of sensitive form inputs in shared environments. Recording flow ID, state ID, event ID, failing property, and mapping error type is sufficient to isolate most issues.

## 16. Practice exercise: distinguishing event, user value, and model value

A `view-state` has model `booking` and bindings:

```xml
<view-state id="editBooking"
            view="booking/edit"
            model="booking">
    <binder>
        <binding property="guestName" />
        <binding property="couponCode" />
    </binder>

    <transition on="applyCoupon" />
    <transition on="continue" to="reviewBooking" />
    <transition on="saveDraft" to="draftSaved" validate="false" />
</view-state>
```

The model normalizes promo codes in its setter:

```java
public void setCouponCode(String couponCode) {
    this.couponCode = couponCode == null
            ? null
            : couponCode.trim().toUpperCase();
}
```

The user types ` spring10 ` and clicks **Apply code**. Assume the validator runs for event `applyCoupon`.

**Questions:**

1. What does `context.getUserEvent()` return?
2. What data does `context.getUserValue("couponCode")` read?
3. What value can `booking.getCouponCode()` hold after the setter?
4. If the user clicks `saveDraft` with `validate="false"`, is the validation method called?
5. If the request omits `couponCode`, should the validator assume the code is an empty string?
6. Can the principal replace checking booking ownership?

**Solution hints:**

- The event is `applyCoupon` because that button event ID was submitted.
- `getUserValue("couponCode")` returns the user-submitted value for the bound property as an `Object`; for a text input it is typically a `String`.
- The model can hold `SPRING10` because the setter trims and uppercases it.
- The `saveDraft` event skips model validation because `validate="false"`, even though binding still runs.
- If the field is omitted, handle the missing state per form policy; do not blindly treat every `null` as an empty string.
- Principal only establishes identity; the authorization service must still verify the user has permission to edit the booking.

## Official References

- [Spring Web Flow 2.5.1 Reference Guide — ValidationContext](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/views.html#view-validation-context)
- [ValidationContext API — Spring Web Flow 2.5.1](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/binding/validation/ValidationContext.html)
- [ValidationContext API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/validation/ValidationContext.html)
- [DefaultValidationContext API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/validation/DefaultValidationContext.html)
- [MappingResults API — Spring Web Flow 3.0.1](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/mapping/MappingResults.html)

Verify against the exact Web Flow version in use, especially when customizing binders, converters, validators, or integrating Spring Security.
