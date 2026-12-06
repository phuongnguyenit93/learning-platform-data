# Displaying Binding and Validation Errors in Views

A hotel booking form requires a check-in date, check-out date, and guest count. A user might type letters into the date field, leave guest count blank, or pick a check-out date earlier than check-in. Spring Web Flow must detect each mistake, keep the user on the right screen, and place the message in the right spot so they can fix the input.

In Spring Web Flow, errors raised when converting request parameters into the model are recorded as **binding errors**; errors caused by data rules are recorded as **validation errors**. Both can be rendered in the view via the error model Web Flow exposes to Spring MVC views, via `MessageContext`, or via JSF's native mechanism. To render them accurately, you need to understand which field an error belongs to, how message codes resolve, and how your view technology accesses errors.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish binding/conversion errors, validation errors, and business errors.
2. Explain how `view-state model` triggers binding and validation when a user submits an event.
3. Display field-level and overall errors in JSP using Spring form tags.
4. Display errors in Thymeleaf using `th:errors` and `#fields`.
5. Display messages with `h:message` and `h:messages` in JSF.
6. Record errors from a validator into `MessageContext` and attach them to the right property.
7. Customize binding error messages using flow-specific `messages.properties`.
8. Keep users on the current view when data is invalid and let them fix inputs.
9. Test flow state, message codes, and rendered HTML together.

## 2. Distinguishing Three Types of Errors

Not every message on a form originates from the same phase.

| Error type | When it occurs | Example | Where handled |
| --- | --- | --- | --- |
| Binding/conversion error | When converting request parameters into model properties | Typing `abc` in a date field | Web Flow binding and `ConversionService` |
| Validation error | After binding succeeds, when checking constraints | Check-out date before check-in date | Bean Validation or validator |
| Business error | When an action/service performs a business operation | Room was just booked by someone else | Action/service records message or returns error result |

All three can appear on the same view, yet they have different causes:

```mermaid
flowchart TD
    A["User submits event"] --> B["Bind request into model"]
    B --> C{"Conversion and binding succeed?"}
    C -->|No| D["Record binding error"]
    D --> R["Re-render view and display errors"]
    C -->|Yes| E["Run model validation"]
    E --> F{"Model valid?"}
    F -->|No| G["Record validation error"]
    G --> R
    F -->|Yes| H["Proceed with transition/action"]
    H --> I{"Business operation succeeds?"}
    I -->|No| J["Record business message or return error result"]
    J --> R
    I -->|Yes| K["Transition to next state"]
```

### 2.1. Binding Error: Data Cannot Enter the Model

HTTP requests send parameters as strings. If `checkinDate` has type `LocalDate` and the user enters `abc`, the converter cannot produce a valid date. Web Flow records a type conversion error on that property.

When a `view-state` specifies `model`, Web Flow performs view-to-model binding while processing events. If binding fails, the flow does not fire the transition event to move on; the view re-renders so the user can correct the input.

### 2.2. Validation Error: Model Received Data That Violates Rules

For example, both dates convert cleanly:

- Check-in date: 2026-12-20.
- Check-out date: 2026-12-18.

Binding succeeds, but business rules require check-out to be after check-in. The validator records an error on the model/message context. The flow keeps the user on the current screen instead of advancing to review.

### 2.3. Business Error: Operation Cannot Complete

The user submits a valid form, but the room runs out just as the service confirms the booking. This is a business error occurring after validation. The action can add a message to `MessageContext` and block the transition so the view displays the error without losing the user's entered data.

## 3. Declaring a Model on a view-state

When a view needs to receive form data, declare the model with the `model` attribute:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking"
         class="com.example.booking.BookingForm" />

    <view-state id="enterBookingDetails"
                view="booking/enterBookingDetails"
                model="booking">
        <binder>
            <binding property="checkinDate" required="true" />
            <binding property="checkoutDate" required="true" />
            <binding property="guestCount" required="true" />
        </binder>

        <transition on="proceed" to="reviewBooking" />
        <transition on="cancel" to="bookingCancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="reviewBooking">
        <transition on="revise" to="enterBookingDetails" />
        <transition on="confirm" to="confirmBooking" />
    </view-state>

    <end-state id="bookingCancelled" />
</flow>
```

In this example:

- `booking` is the model edited by the view.
- `model="booking"` enables Web Flow's binding and validation pipeline.
- `<binder>` restricts which properties can be populated from the form.
- The `proceed` event advances only if binding and validation pass.
- The `cancel` event skips binding and validation so the user can cancel even when form data is invalid.

Explicitly declaring `<binder>` limits which fields allow binding. Without a binder configuration, public properties on the model may by default be eligible to receive view data, which must be evaluated for mass-assignment security.

## 4. Spring BindingModel Bridges Errors to Spring Views

When Spring Web Flow renders an MVC view with a model, it supplies a binding wrapper for that model. In Web Flow's API, `BindingModel` implements Spring's `BindingResult`/`Errors`. It holds:

- The model object being bound.
- Mapping results from request to model.
- Field errors and object/global errors.
- Messages recorded in `MessageContext` for that model.

Thanks to this adapter, Spring MVC view tools can use familiar error-rendering patterns. With JSP, that is Spring form tags. With Thymeleaf Spring integration, that is `th:errors` and `#fields`.

Model names must stay consistent. If the flow uses `model="booking"`, the form view must bind to object `booking`; never declare the form object as `reservation` and expect Spring to attach `booking`'s errors to it automatically.

## 5. Displaying Errors in JSP with Spring Form Tags

Spring Web Flow exposes a `BindingModel` compatible with Spring `BindingResult` so Spring form tags can read values and errors.

### 5.1. Displaying Overall and Field-Level Errors

Example `enterBookingDetails.jsp`:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form modelAttribute="booking"
           method="post"
           action="${flowExecutionUrl}">

    <div class="form-errors" role="alert">
        <form:errors path="*" element="div" cssClass="error-summary" />
    </div>

    <div class="field">
        <form:label path="checkinDate">Check-in date</form:label>
        <form:input path="checkinDate"
                    cssErrorClass="input-invalid" />
        <form:errors path="checkinDate"
                     element="span"
                     cssClass="field-error" />
    </div>

    <div class="field">
        <form:label path="checkoutDate">Check-out date</form:label>
        <form:input path="checkoutDate"
                    cssErrorClass="input-invalid" />
        <form:errors path="checkoutDate"
                     element="span"
                     cssClass="field-error" />
    </div>

    <div class="field">
        <form:label path="guestCount">Guests</form:label>
        <form:input path="guestCount"
                    cssErrorClass="input-invalid" />
        <form:errors path="guestCount"
                     element="span"
                     cssClass="field-error" />
    </div>

    <button type="submit" name="_eventId_proceed">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form:form>
```

Meaning:

- `modelAttribute="booking"` links the form to the flow model.
- `path="*"` displays errors across the object, useful for a top-of-form error summary.
- `path="checkinDate"` displays errors for only that single property.
- `cssErrorClass` adds a CSS class when the field has an error.
- `element` specifies the HTML element wrapping the message.

When there are no matching errors, `<form:errors>` outputs nothing. You can conditionally render a summary container via CSS/view logic to avoid leaving an empty box.

### 5.2. Centralizing Errors at the Top of the Form

A long form benefits from a summary area so users know what to fix:

```jsp
<div class="error-summary" role="alert" aria-live="polite">
    <strong>Please check your information:</strong>
    <form:errors path="*" element="ul" />
</div>
```

If you also want each error beside its input, keep the per-field `<form:errors>` tags as shown above. Both patterns can be combined: a summary at the top and a short message next to the invalid field.

### 5.3. Do Not Manually Construct Fake BindingResult Attributes

In standard Spring MVC, Spring form tags rely on a model attribute and matching `BindingResult`. In a flow, let Web Flow supply `BindingModel` under the exact `model` name; do not craft a dummy error object in request scope and attach it manually to the form.

## 6. Displaying Errors in Thymeleaf

With Thymeleaf Spring integration, `th:object` selects the model object and `#fields` utilities read errors bound to that object.

### 6.1. Displaying Field-Level Errors

Example `enterBookingDetails.html`:

```html
<form th:object="${booking}"
      th:action="${flowExecutionUrl}"
      method="post">

    <div th:if="${#fields.hasAnyErrors()}"
         class="error-summary"
         role="alert">
        <strong>Please check your information:</strong>
        <ul>
            <li th:each="error : ${#fields.detailedErrors()}"
                th:text="${error.message}">
                Error message
            </li>
        </ul>
    </div>

    <div class="field">
        <label for="checkinDate">Check-in date</label>
        <input id="checkinDate"
               type="date"
               th:field="*{checkinDate}"
               th:classappend="${#fields.hasErrors('checkinDate')} ? ' input-invalid' : ''" />
        <p th:if="${#fields.hasErrors('checkinDate')}"
           th:errors="*{checkinDate}"
           class="field-error">
            Check-in date error
        </p>
    </div>

    <div class="field">
        <label for="checkoutDate">Check-out date</label>
        <input id="checkoutDate"
               type="date"
               th:field="*{checkoutDate}"
               th:classappend="${#fields.hasErrors('checkoutDate')} ? ' input-invalid' : ''" />
        <p th:if="${#fields.hasErrors('checkoutDate')}"
           th:errors="*{checkoutDate}"
           class="field-error">
            Check-out date error
        </p>
    </div>

    <button type="submit" name="_eventId_proceed">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel">
        Cancel
    </button>
</form>
```

Key expressions:

- `th:object="${booking}"` selects the form-backing object.
- `th:field="*{checkinDate}"` binds the input to the property.
- `#fields.hasErrors('checkinDate')` checks whether the field has errors.
- `th:errors="*{checkinDate}"` renders the field's messages.
- `#fields.detailedErrors()` iterates over error details to build a summary.

### 6.2. Distinguishing Field Errors and Global Errors

`#fields.detailedErrors()` returns detailed error descriptors, including a `global` flag to distinguish field-level errors from object-wide errors. Example:

```html
<ul th:if="${#fields.hasAnyErrors()}">
    <li th:each="error : ${#fields.detailedErrors()}"
        th:class="${error.global} ? 'global-error' : 'field-error'">
        <span th:text="${error.global} ? '*' : error.fieldName">
            Field
        </span>
        <span th:text="${error.message}">Message</span>
    </li>
</ul>
```

If you need to display errors outside a `<form>`, Thymeleaf supports variable expressions instead of selection expressions:

```html
<div th:errors="${booking}">Object-level errors</div>
<div th:errors="${booking.checkinDate}">Check-in date errors</div>
<div th:errors="${booking.*}">All errors on booking</div>
```

Keep the exact same object name between `model="booking"` and `th:object="${booking}"` to avoid reading the wrong binding errors.

## 7. Displaying Errors in JSF/Facelets

With JSF, Spring Web Flow integrates `MessageContext` with JSF's messaging system. You can use standard components:

```xml
<h:form id="bookingForm">
    <h:messages id="allMessages"
                globalOnly="false"
                layout="list"
                styleClass="error-summary" />

    <h:outputLabel for="checkinDate"
                   value="Check-in date" />
    <h:inputText id="checkinDate"
                 value="#{booking.checkinDate}">
        <f:convertDateTime pattern="yyyy-MM-dd" />
    </h:inputText>
    <h:message for="checkinDate"
               styleClass="field-error" />

    <h:outputLabel for="checkoutDate"
                   value="Check-out date" />
    <h:inputText id="checkoutDate"
                 value="#{booking.checkoutDate}">
        <f:convertDateTime pattern="yyyy-MM-dd" />
    </h:inputText>
    <h:message for="checkoutDate"
               styleClass="field-error" />

    <h:commandButton value="Continue" action="proceed" />
</h:form>
```

- `h:message` displays messages attached to a specific component.
- `h:messages` displays a list of messages; `globalOnly="false"` allows showing non-global messages too.
- Messages added to Web Flow's `MessageContext` can appear alongside JSF messages inside `h:messages` when properly integrated.

Do not apply Spring form taglibs or Thymeleaf `#fields` to Facelets. Each view technology has its own error-rendering mechanism, while error data can still be managed centrally by Web Flow.

## 8. Recording Errors into MessageContext from a Validator

`MessageContext` is where Web Flow stores messages throughout flow execution. It supports three severities:

| Severity | When used |
| --- | --- |
| `error` | Invalid data or operation cannot proceed |
| `warning` | Advisory condition, though the user can still proceed |
| `info` | Informational result or guidance |

A message can be tied to a property via `source`, or left as a general message by omitting `source`.

### 8.1. Per-View-State Validator

With model name `booking` and view-state `enterBookingDetails`, Web Flow can automatically discover bean `bookingValidator` and call `validateEnterBookingDetails`:

```java
package com.example.booking;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.stereotype.Component;
import org.springframework.binding.validation.ValidationContext;

import java.time.LocalDate;

@Component
public class BookingValidator {

    public void validateEnterBookingDetails(
            BookingForm booking,
            ValidationContext context) {

        MessageContext messages = context.getMessageContext();
        LocalDate today = LocalDate.now();

        if (booking.getCheckinDate() == null
                || !booking.getCheckinDate().isAfter(today)) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkinDate")
                    .code("booking.checkinDate.notFuture")
                    .defaultText("Check-in date must be after today.")
                    .build());
        }

        if (booking.getCheckinDate() != null
                && booking.getCheckoutDate() != null
                && !booking.getCheckoutDate()
                        .isAfter(booking.getCheckinDate())) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkoutDate")
                    .code("booking.checkoutDate.afterCheckin")
                    .defaultText("Check-out date must be after check-in date.")
                    .build());
        }
    }
}
```

Web Flow invokes the validator after model binding, unless validation is disabled on the transition. Bean names follow the `${model}Validator` convention; method names follow `validate${state}`.

### 8.2. Validator Placed Inside the Model

When rules belong tightly to the model, you can define the validation method directly on the model class:

```java
public void validateEnterBookingDetails(ValidationContext context) {
    MessageContext messages = context.getMessageContext();

    if (checkoutDate != null
            && checkinDate != null
            && !checkoutDate.isAfter(checkinDate)) {
        messages.addMessage(new MessageBuilder()
                .error()
                .source("checkoutDate")
                .defaultText("Check-out date must be after check-in date.")
                .build());
    }
}
```

Web Flow automatically invokes `validate${state}` when validating the model in the matching state. If the model defines both a default `validate` method and a state-specific method, the state-specific method runs first, followed by the default method.

### 8.3. Recording Overall Object Errors

When an error does not belong to a single field, omit `source`:

```java
messages.addMessage(new MessageBuilder()
        .error()
        .code("booking.policy.notAllowed")
        .defaultText("This booking request does not meet the current policy.")
        .build());
```

This message is an object/flow-level error. Display it in the top-of-form summary or global message area rather than attaching it to an unrelated input.

### 8.4. Reusing Existing Spring Validators

A Web Flow convention validator can also accept Spring MVC `Errors`. This helps when reusing validators already written for Spring MVC. `MessageContextErrors` is the adapter letting Spring `Errors` write errors into Web Flow's `MessageContext`.

Avoid maintaining two separate, independent error pipelines when unnecessary. Let the validator accept the `Errors` provided by Web Flow, or bridge errors from the validator into `MessageContext` via the built-in integration.

## 9. Using Bean Validation for Field Errors

For straightforward constraints, place annotations on the model:

```java
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.format.annotation.DateTimeFormat;
import java.time.LocalDate;

public class BookingForm {

    @NotNull
    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate checkinDate;

    @NotNull
    @DateTimeFormat(iso = DateTimeFormat.ISO.DATE)
    private LocalDate checkoutDate;

    @NotNull
    @Min(1)
    private Integer guestCount;

    // getters/setters
}
```

Spring Web Flow supports Bean Validation (JSR-303/Jakarta Bean Validation) when a validation provider is configured in the application. Annotations validate individual properties; cross-property rules such as check-out after check-in typically require a class-level constraint or programmatic validator.

When using validation groups, you can specify `validation-hints` on a `view-state` to select the right group for each step. For example, an initial entry step validates only required fields; the confirmation step adds policy validation groups.

## 10. Customizing Message Codes for Binding Errors

When binding fails due to type conversion, Web Flow automatically generates message codes. With model class `BookingForm` (whose short name in this example is `bookingForm`) and property `checkinDate`, keys follow this pattern:

```properties
bookingForm.checkinDate.typeMismatch=Check-in date must follow the yyyy-MM-dd format.
typeMismatch=Field {0} has an invalid format.
```

Web Flow looks up the specific key first:

```text
<model>.<property>.<errorCode>
bookingForm.checkinDate.typeMismatch
```

If not found, it tries the generic key by error code:

```text
<errorCode>
typeMismatch
```

In the generic message, the field name is passed as argument `{0}`. This lets an application provide one general fallback for all type conversion errors while overriding specific high-value fields.

### 10.1. Placing Message Bundles Next to the Flow

You can place bundle files inside the flow definition directory:

```text
booking/
├── booking.xml
├── messages.properties
├── messages_vi.properties
├── messages_en.properties
└── enterBookingDetails.html
```

Example `messages_vi.properties`:

```properties
bookingForm.checkinDate.typeMismatch=Ngày nhận phòng phải theo định dạng yyyy-MM-dd.
booking.checkinDate.notFuture=Ngày nhận phòng phải sau hôm nay.
booking.checkoutDate.afterCheckin=Ngày trả phòng phải sau ngày nhận phòng.
booking.policy.notAllowed=Yêu cầu đặt phòng không đáp ứng chính sách hiện tại.
typeMismatch=Trường {0} không đúng định dạng.
```

Example `messages_en.properties`:

```properties
bookingForm.checkinDate.typeMismatch=Enter the check-in date as yyyy-MM-dd.
booking.checkinDate.notFuture=Check-in date must be in the future.
booking.checkoutDate.afterCheckin=Check-out date must be after check-in.
booking.policy.notAllowed=This booking request does not meet the current policy.
typeMismatch=The {0} field has an invalid format.
```

Flow-specific message bundles keep journey-scoped messages from bloating the application-wide catalog. For messages shared across flows, place them in the application-level `MessageSource`.

### 10.2. Code and defaultText

When writing:

```java
new MessageBuilder()
    .error()
    .source("checkinDate")
    .code("booking.checkinDate.notFuture")
    .defaultText("Check-in date must be after today.")
    .build();
```

- `code` is the key used to resolve the message by locale.
- `defaultText` is the fallback text if the message code cannot be found.
- `source` attaches the message to a property so the view can render it beside the field.

Do not hardcode all message wording in Java if the application must support multiple languages. Keep codes stable and store localized text in message bundles.

## 11. Staying on the Current View When Errors Occur

If binding fails, Web Flow does not fire the flow event to continue the transition. If a validator records error messages, the flow likewise should not leave the `view-state` on transitions requiring valid data. The view re-renders with errors so the user can fix them.

Example:

```xml
<view-state id="enterBookingDetails" model="booking">
    <transition on="proceed" to="reviewBooking" />
    <transition on="cancel" to="bookingCancelled"
                bind="false" validate="false" />
</view-state>
```

Behavior:

- `proceed`: binding and validation run. If errors exist, the flow stays on `enterBookingDetails` and the view displays errors.
- `cancel`: binding and validation are skipped so the user can leave the form even when current data is invalid.

Note: `validate="false"` only disables validation; binding still runs. `bind="false"` disables binding for that transition. On a Cancel button that does not need form data, both are typically set.

### 11.1. Preserving Values Entered by the User

When type conversion fails, the model property cannot hold the invalid-type value. However, Web Flow retains the binding/mapping result so view binding can display both the error and the rejected input according to the view technology's behavior. Therefore, do not wipe the model or instantiate a fresh object immediately after an error, or users may lose data they need to edit.

### 11.2. Do Not Clear Messages Too Early

Do not call `messageContext.clearMessages()` before the view gets a chance to render errors. If an action needs to clear stale messages, define the exact start of a new operation and clear only messages that no longer apply.

## 12. Displaying Business Errors from a Transition Action

Some errors appear only after calling a service, such as a room being booked by another guest. A transition action can return `false` to block the transition and record a message:

```xml
<view-state id="reviewBooking">
    <transition on="confirm" to="bookingConfirmed">
        <evaluate expression="bookingAction.confirm(booking, messageContext)" />
    </transition>
</view-state>
```

Action:

```java
public boolean confirm(BookingForm booking, MessageContext messages) {
    try {
        bookingService.confirm(booking);
        return true;
    } catch (RoomNotAvailableException ex) {
        messages.addMessage(new MessageBuilder()
                .error()
                .code("booking.room.noLongerAvailable")
                .defaultText("This room was just booked. Please select another room.")
                .build());
        return false;
    }
}
```

With a POJO action, boolean `false` prevents the transition; the view re-renders and the message can display. Results `success`, `yes`, or `true` allow the transition; other values prevent advancing. Keep return contracts explicit and test them.

This is a business error, not a binding error. Do not attach it to `checkinDate` when the actual problem is room availability. Use a global message at the top of the form instead.

## 13. Ajax: Re-Rendering the Error Region Too

If a form uses Ajax to check a field or refresh a section, the fragment containing messages must be re-rendered alongside the updated data. Example:

```xml
<view-state id="enterBookingDetails" model="booking">
    <transition on="checkAvailability">
        <evaluate expression="bookingAction.checkAvailability(booking, messageContext)" />
        <render fragments="availabilityResult,bookingErrors" />
    </transition>
</view-state>
```

The view needs matching fragment/DOM IDs:

```html
<div id="availabilityResult">
    <!-- Availability check result -->
</div>

<div id="bookingErrors" role="alert">
    <!-- Validation or business messages -->
</div>
```

`<render>` instructs Web Flow to re-render the listed regions; the view technology and Ajax handler must support partial rendering. If you re-render only the result region without the error region, users may never see new messages even though `MessageContext` recorded them.

For automatic binding/validation errors, Web Flow re-renders the current view per the form-processing lifecycle. For custom Ajax events, inspect the actual response and ensure error fragments are included in the update list.

## 14. Designing Clear and Accessible Messages

Good error messages clearly identify:

- Which field needs fixing.
- Which value or rule was not satisfied.
- How to fix it.

Examples:

| Avoid | Prefer |
| --- | --- |
| `Invalid value` | `Check-in date must follow the yyyy-MM-dd format.` |
| `Validation failed` | `Guest count must be between 1 and 8.` |
| `Error 409` | `This room was just booked. Please choose another room.` |
| `Unexpected exception in BookingService` | `Unable to confirm booking yet. Please try again.` |

Beyond wording:

- Place errors next to fields and provide a summary at the top of the form when multiple errors occur.
- Use `aria-describedby` to link inputs to their error elements.
- Set `aria-invalid="true"` when a field has an error.
- Never rely solely on red color to convey errors.
- Ensure messages are readable by screen readers and have sensible focus order.
- Never expose stack traces, database table names, tokens, or internal data.
- Let the framework escape message output; never concatenate untrusted HTML into messages.

## 15. Testing Binding and Validation Errors

Tests must prove three things: errors are created accurately, the flow does not advance erroneously, and the view displays helpful messages.

### 15.1. Test Matrix

| Submitted input | Phase | Expected result |
| --- | --- | --- |
| `checkinDate=abc` | Binding/conversion | `typeMismatch` recorded; stays on form; date error shown |
| Blank `checkinDate` | Required/Bean Validation | Required error shown |
| Check-out before check-in | Programmatic validation | Error shown on `checkoutDate` |
| Guest count `0` | Bean Validation | `Min` constraint error shown |
| Room just sold out | Business action | Transition blocked; global message shown |
| Click Cancel while form invalid | Cancel transition | Skips binding/validation and ends as cancelled |
| Vietnamese locale | Message resolution | Picks Vietnamese message |
| English locale | Message resolution | Picks English message |
| Specific key absent | Message fallback | Falls back to generic error key if present |

### 15.2. Testing the Flow

With `AbstractXmlFlowExecutionTests`:

1. Start the flow and assert the state is `enterBookingDetails`.
2. Send event `proceed` with an unconvertible request parameter.
3. Assert the flow stays in `enterBookingDetails`.
4. Check `MessageContext` has an error for the expected source/property.
5. Submit convertible values violating the date rule.
6. Assert the validator adds the message and the transition does not fire.
7. Submit completely valid data and assert the flow moves to `reviewBooking`.

When inspecting messages, access `MessageContext` from the test fixture's request context and use `hasErrorMessages()`, `getAllMessages()`, or `getMessagesBySource("checkinDate")`. How you retrieve the request context depends on your test harness.

### 15.3. Testing the View

Flow execution tests do not prove HTML renders accurately. Add MVC/browser integration tests:

- JSP: response contains `form:errors` output at fields and summary.
- Thymeleaf: response contains `th:errors` text and error CSS classes.
- JSF: response contains `h:message`/`h:messages` output.
- Verify message wording by locale.
- Verify invalid fields have expected CSS classes/ARIA attributes.
- Verify invalid requests do not invoke persistence actions.

## 16. Common Pitfalls When Displaying Messages

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Flow stays on view but no error is visible | View does not render `BindingResult`/`MessageContext` errors | Use Spring form tags, Thymeleaf `#fields`, or JSF message components properly |
| Error appears at top of form instead of beside field | Message lacks `source`, or `source` mismatches property | Add `source("checkinDate")` and verify field name |
| JSP does not show form errors | `modelAttribute` differs from `view-state` `model` | Align both to `booking` |
| Thymeleaf cannot find errors | Missing `th:object` or wrong expression | Set `th:object="${booking}"` and use `*{field}` |
| JSF shows JSF errors but not Web Flow messages | Missing `h:messages` or broken integration | Check Faces/Web Flow integration |
| Binding error shows only generic text | Missing specific key in message bundle | Add `bookingForm.checkinDate.typeMismatch` |
| Message code does not resolve | Typo in bundle key or bundle not loaded | Check filename, locale, and code |
| Errors vanish right after postback | Action clears messages or swaps model too early | Do not clear messages before rendering |
| Clicking Cancel still triggers validation | Transition disables only validation, or disables neither | Set `bind="false" validate="false"` when appropriate |
| Ajax errors do not update | Error fragment omitted from render list | Add error fragment ID to `<render>` |
| Message leaks internal system details | Raw exception message passed straight to view | Map to safe business messages |

## 17. Practice Exercise

Build a `customer-registration` form with model `registration` and view-state `enterRegistration`. Fields:

- `email`: required and valid format.
- `displayName`: required.
- `birthDate`: must be a date in the past.
- `password` and `confirmPassword`: must match.

Requirements:

1. Declare `model="registration"` and a `<binder>` permitting only those five properties.
2. Use Bean Validation for simple constraints.
3. Write `registrationValidator.validateEnterRegistration(...)` for the birth date rule and password confirmation match.
4. Attach errors to the right fields using `MessageBuilder.source(...)`; password mismatch error should attach to `confirmPassword`.
5. Create `messages.properties` and `messages_vi.properties` for message codes.
6. Render field errors and an error summary using JSP or Thymeleaf.
7. On valid submit, call a service to create the account; if the email was just registered, display a business message and keep the form.
8. Add a Cancel button skipping binding/validation.
9. Write tests covering conversion errors, validation errors, business errors, locales, and cancel.

**Self-check questions:**

- If a user enters `abc` into `birthDate`, does the error occur in binding or validation?
- Why does a `checkinDate` error need `source("checkinDate")` to appear beside the right input?
- What data does `BindingModel` let Spring form tags read?
- When should you use `h:messages` instead of `h:message`?
- Why might a Cancel transition need both `bind="false"` and `validate="false"`?
- If Ajax updates the result fragment without updating the error fragment, what will the user see?

## 18. Pre-Completion Form Checklist

- [ ] `view-state` declares the right model via `model`.
- [ ] `<binder>` permits only properties expected from the request.
- [ ] Binding errors and validation errors are cleanly separated in design.
- [ ] Validators attach errors to the right properties or intentionally create global errors.
- [ ] JSP/Thymeleaf/JSF uses the appropriate message rendering mechanism.
- [ ] Error summaries and field messages do not create confusing duplicates.
- [ ] Message bundles contain specific keys and sensible fallbacks.
- [ ] Message wording is localized by locale.
- [ ] Error transitions keep users on the view to fix inputs.
- [ ] Cancel transitions have appropriate binding/validation settings.
- [ ] Ajax fragments include the error message region for partial updates.
- [ ] Tests cover flow state, message source/code, and rendered HTML.
- [ ] No internal details or sensitive data are exposed.

## 19. Takeaways

- Binding errors happen when request inputs cannot convert to model properties; validation errors happen when the model receives values that violate rules.
- When a `view-state` declares `model`, Web Flow binds and validates automatically during event processing. Binding failures re-render the view instead of advancing.
- `BindingModel` implements Spring `BindingResult`/`Errors`, allowing Spring form tags and Spring views to read errors.
- JSP uses `form:errors`; Thymeleaf uses `th:errors` and `#fields`; JSF uses `h:message`/`h:messages`.
- `MessageContext` holds `error`, `warning`, and `info` messages. Use `source` to attach errors to fields; omit `source` for global errors.
- Validators can live inside the model or in a Spring bean following the `${model}Validator` and `validate${state}` conventions.
- Binding conversion errors can be resolved via `<model>.<property>.<errorCode>`, falling back to the generic error code.
- Flow-specific `messages.properties` keep messages scoped to the flow and support multiple locales.
- Cancel transitions can skip binding and validation so users can exit an invalid form.
- Tests must verify that messages are created, the flow stays in the expected state, and the view actually renders the error text.

### References

- [Spring Web Flow 3.0.2 Reference Guide — Binding to a Model](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_binding_to_a_model)
- [Spring Web Flow 3.0.2 Reference Guide — Validating a Model](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_validating_a_model)
- [Spring Web Flow 3.0.2 Reference Guide — Working with Messages](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_working_with_messages)
- [Spring Web Flow 3.0.1 Javadoc — BindingModel](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/view/BindingModel.html)
- [Spring Web Flow 3.0.1 Javadoc — MessageContext](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/message/MessageContext.html)
- [Spring Web Flow 3.0.1 Javadoc — MessageContextErrors](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/message/MessageContextErrors.html)
- [Spring Web Flow 3.0.1 Javadoc — ValidationContext](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/validation/ValidationContext.html)
- [Spring Framework 6.2 Javadoc — ErrorsTag](https://docs.spring.io/spring-framework/docs/6.2.15/javadoc-api/org/springframework/web/servlet/tags/form/ErrorsTag.html)
- [Thymeleaf 3.1 + Spring — Displaying errors](https://www.thymeleaf.org/doc/tutorials/3.1/thymeleafspring.html#displaying-errors)
