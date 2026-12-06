# Preserving User Input When Type Conversion Fails

## 1. Problem: Right Intent, Wrong Data Type

A booking form has a **Guest Count** field. The Java model declares the property as `Integer` because the service expects a whole number:

```java
public class BookingForm {
    private Integer guestCount;

    public Integer getGuestCount() {
        return guestCount;
    }

    public void setGuestCount(Integer guestCount) {
        this.guestCount = guestCount;
    }
}
```

The user types `two` instead of `2` and clicks **Continue**. The browser submits the form value as a string:

```text
guestCount=two
```

Spring Web Flow must convert the string `two` into an `Integer` before assigning it to `BookingForm.guestCount`. Conversion fails. If the view only reads `bookingForm.guestCount`, the user may see a blank input or the previous value rather than the word `two` they just typed.

That creates a frustrating experience: users have to recall what they entered. On multi-field forms, losing a mistyped value forces repeated re-entry.

**Lesson goal:** understand how Web Flow preserves binding errors, why transitions do not execute when type conversion fails, and how views redisplay the submitted value alongside an error message next to the right field. After this lesson, you will be able to handle numeric, date, enum, and custom-type fields.

## 2. Distinguishing the Model Value from the Submitted Value

During binding, distinguish two values:

- **Model value:** the typed Java property, e.g., `Integer guestCount`.
- **Rejected value:** the string the user submitted that could not convert to the target type, e.g., `"two"`.

When conversion fails, Spring cannot assign `"two"` to an `Integer` property. The model value may remain `null` or retain its prior valid value. Even so, the binding error keeps information about the field and the rejected value so the view can redisplay it.

```mermaid
sequenceDiagram
    participant U as User
    participant V as View
    participant F as Spring Web Flow
    participant M as BookingForm

    U->>V: Enter guestCount = "two"
    V->>F: POST event continue
    F->>F: Read request parameter as String
    F->>F: Convert String -> Integer
    F-->>F: Conversion fails
    F->>F: Record binding error + rejected value "two"
    Note over F: Do not execute successful transition
    F->>V: Re-render current view-state
    V->>U: Display "two" and type error message
```

The key point is that **an unconvertible value does not become a valid model value**. Web Flow preserves the binding error for the user to correct, while the view must use a binding-aware mechanism to read the rejected value on re-render.

### 2.1. Why Not Read Only the Java Property?

Suppose the model currently holds `guestCount = 3`. The user changes it to `two`.

| Component | Value after POST |
| --- | --- |
| Request parameter | String `"two"` |
| Model property `guestCount` | Still `3` if old value was untouched |
| Binding error | `typeMismatch` for field `guestCount` |
| Rejected value | String `"two"` |
| Value that should re-appear in the input box | `"two"` |

If the view renders `bookingForm.guestCount` directly, the user sees `3` even though they just entered `two`. The model value reflects typed state; the rejected value reflects the text needing correction.

### 2.2. Conversion Errors Differ from Validation Errors

Both errors typically cause the form to re-render, yet they occur at different stages:

| Scenario | Conversion | Validation |
| --- | --- | --- |
| User enters | `two` | `99` |
| Target type | `Integer` | `Integer` |
| Conversion | Fails | Succeeds |
| Model receives value | Cannot assign new value | Assigns `99` |
| Error | `typeMismatch` | E.g., `Max` or `guestCount.tooLarge` |
| Redisplayed value | Rejected value `"two"` | Model value `99` |

Conversion checks whether a string can represent the target type. Validation checks whether the converted value satisfies business rules. Handle each at its proper stage.

## 3. How Does Web Flow Handle Binding Failures?

When a `view-state` declares `model`, Web Flow performs view-to-model binding upon receiving a postback:

1. Read request parameters allowed to bind.
2. Convert strings to the model property types.
3. Assign successfully converted values.
4. Record errors for any fields that fail conversion.
5. Proceed to validation and transitions only if binding completes as required.

If binding fails, Web Flow **does not transition to the next state**. It re-renders the current `view-state` so the user can fix the input.

Example:

```xml
<view-state id="editBooking"
            view="booking/edit"
            model="bookingForm">
    <transition on="continue" to="reviewBooking" />
</view-state>
```

If `guestCount=two` fails to convert to `Integer`, the flow does not advance to `reviewBooking`. The user stays on `editBooking` and can re-enter a value.

### 3.1. Which Scope Can Hold the `view-state` Model?

The object named by `model` can live in a flow-accessible scope, such as `flowScope` or `viewScope`. Example:

```xml
<var name="bookingForm"
     class="com.example.booking.BookingForm" />

<view-state id="editBooking"
            view="booking/edit"
            model="bookingForm">
    <transition on="continue" to="reviewBooking" />
</view-state>
```

`bookingForm` is created for the flow execution. Binding errors attach to the current view processing so Web Flow can re-render the form properly. Never recreate or replace the model on every error render, or valid data already entered in other fields can be lost.

### 3.2. Binding Occurs Before Validation

Web Flow binds before invoking model validation. When a field fails conversion, there is no typed value for a validator to inspect for that field. Therefore, do not write a validator that tries to parse `"two"` into a number again when the framework already reported `typeMismatch`.

Validation is suited for rules like:

- Guest count must be greater than 0.
- Guest count must not exceed room capacity.
- Check-out date must be after check-in date.

Conversion is suited for turning `"2"` into `Integer` or `"2026-12-15"` into `LocalDate` per a registered formatter.

## 4. Declaring Model and Binder Explicitly

A form should use a dedicated DTO rather than binding directly to a Hibernate/JPA entity. The DTO holds only fields the user is permitted to enter:

```java
public class BookingForm {

    private Integer guestCount;
    private LocalDate checkIn;
    private LocalDate checkOut;

    public Integer getGuestCount() {
        return guestCount;
    }

    public void setGuestCount(Integer guestCount) {
        this.guestCount = guestCount;
    }

    public LocalDate getCheckIn() {
        return checkIn;
    }

    public void setCheckIn(LocalDate checkIn) {
        this.checkIn = checkIn;
    }

    public LocalDate getCheckOut() {
        return checkOut;
    }

    public void setCheckOut(LocalDate checkOut) {
        this.checkOut = checkOut;
    }
}
```

Flow XML:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="bookingForm"
         class="com.example.booking.BookingForm" />

    <view-state id="editBooking"
                view="booking/edit"
                model="bookingForm">
        <binder>
            <binding property="guestCount" required="true" />
            <binding property="checkIn" required="true" />
            <binding property="checkOut" required="true" />
        </binder>

        <transition on="continue" to="reviewBooking" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="confirm" to="completed" />
        <transition on="revise" to="editBooking" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

Here:

- `model="bookingForm"` enables binding and validation for the `view-state`.
- `<binder>` restricts which properties may bind.
- `required="true"` raises an error if a mandatory field is left blank.
- The `continue` event advances to `reviewBooking` only after binding succeeds.
- The `cancel` event uses `bind="false"` and `validate="false"` because the user may want to cancel without fixing invalid fields.

Without `<binder>`, public model properties can become eligible for binding by default. For forms carrying sensitive data or domain objects, that creates a mass assignment risk. Declare bindable fields explicitly.

## 5. Re-rendering Rejected Values in JSP

With Spring MVC/JSP view integration, Spring provides a form tag library aware of the form-backing object and binding errors. Use `<form:input>` to render fields and `<form:errors>` to show matching errors.

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<h1>Booking Details</h1>

<form:form modelAttribute="bookingForm"
           method="post"
           action="${flowExecutionUrl}">

    <div class="field">
        <form:label path="guestCount">Number of Guests</form:label>
        <form:input path="guestCount"
                    id="guestCount"
                    type="text" />
        <form:errors path="guestCount"
                     cssClass="field-error" />
    </div>

    <div class="field">
        <form:label path="checkIn">Check-in Date</form:label>
        <form:input path="checkIn"
                    id="checkIn"
                    type="text" />
        <form:errors path="checkIn"
                     cssClass="field-error" />
    </div>

    <button type="submit"
            name="_eventId_continue"
            value="continue">
        Continue
    </button>

    <button type="submit"
            name="_eventId_cancel"
            value="cancel">
        Cancel
    </button>
</form:form>
```

When `guestCount` fails conversion, a binding-aware view prioritizes the field's rejected value instead of reading `bookingForm.guestCount` directly. As a result, the string the user just typed reappears in the box with the error right beneath it.

### 5.1. Rendering Patterns That Lose Entered Values

Hand-written HTML like the snippet below reads only the model value:

```jsp
<input type="text"
       name="guestCount"
       value="${bookingForm.guestCount}" />
```

If the model still holds `3` while the rejected value is `"two"`, this renders `3`. The user never sees the mistyped string they need to fix.

This is only an illustration of reading the model property directly, not a safe production rendering pattern. If you must hand-write HTML, your view integration must expose the binding status/rejected value for that field. Do not read directly from the model assuming it always reflects the latest request input. You must also HTML-escape rejected values before placing them inside a `value` attribute.

### 5.2. Do Not Echo Sensitive Values

Do not automatically re-populate passwords, one-time verification codes, payment tokens, or secrets into forms after an error. Render those fields blank or per your security policy, even while ordinary fields preserve rejected values.

## 6. Displaying Conversion Error Messages

Spring Web Flow generates messages for certain binding failures, including type conversion errors. For field `checkIn` on model `Booking`, the standard error code is `typeMismatch`.

Web Flow resolves messages starting with specific keys such as:

```text
<lowercase model name>.<property name>.typeMismatch
```

Example for model `Booking`:

```properties
booking.checkinDate.typeMismatch=Check-in date must follow yyyy-MM-dd format.
typeMismatch=Field {0} has an invalid format.
```

For model `BookingForm` and property `guestCount`, the specific key is typically:

```properties
bookingForm.guestCount.typeMismatch=Please enter the guest count as a number, e.g., 2.
typeMismatch=Value for field {0} is not the expected data type.
```

If no specific key is found, Web Flow falls back to the generic `typeMismatch` key. The field name is passed as a message argument so the fallback message can identify which field failed.

### 6.1. Flow-Scoped Message Bundles

You can place `messages.properties` in the same folder as your flow definition:

```text
booking/
├── booking-flow.xml
├── messages.properties
└── booking/
    └── edit.jsp
```

Example `messages.properties`:

```properties
bookingForm.guestCount.typeMismatch=Please enter the guest count using digits.
bookingForm.checkIn.typeMismatch=Check-in date does not match yyyy-MM-dd format.
typeMismatch=Field {0} has an invalid format.
```

If the application supports multiple languages, create locale bundles such as `messages_vi.properties` and `messages_en.properties`. Never expose internal exceptions or Java class names in user-facing messages.

### 6.2. Distinguishing Field Errors from Form-Wide Errors

`typeMismatch` usually attaches to a single property. Place `<form:errors path="guestCount"/>` next to the corresponding input. You may add a summary error area at the top of the form so users immediately notice the form needs correction.

Avoid showing only a generic "Invalid data" banner at the top of the page without marking which fields need fixing. On long forms, users need to know the exact error location.

## 7. Configuring Converters and Formatters Consistently

Web Flow uses Spring's type conversion and formatting system for most conversion needs. This lets Spring MVC and Web Flow share identical conversion rules when both are wired to a common `FormattingConversionService`.

### 7.1. Distinguishing `Converter` and `Formatter`

| Component | Role | Example |
| --- | --- | --- |
| `Converter<S,T>` | Converts one object type to another | `String` to `Integer` |
| `Formatter<T>` | Parses locale-aware strings and prints objects as strings | `LocalDate` to display date string |
| `ConversionService` | Registers and executes converters/formatters | Used when Web Flow binds requests to models |

For user-entered text, `Formatter` is often a better fit when rules depend on locale, such as decimal separators or date formats.

### 7.2. Example Formatter for Guest Count

A formatter should reject invalid input by throwing a conversion exception rather than silently returning `0` or a default value:

```java
public class GuestCountFormatter implements Formatter<Integer> {

    @Override
    public Integer parse(String text, Locale locale)
            throws ParseException {
        String value = text == null ? "" : text.trim();

        if (!value.matches("[0-9]{1,2}")) {
            throw new ParseException(
                "Guest count must contain one or two digits",
                0
            );
        }

        return Integer.valueOf(value);
    }

    @Override
    public String print(Integer value, Locale locale) {
        return value == null ? "" : value.toString();
    }
}
```

When the user types `two`, `parse` throws `ParseException`; Web Flow records the conversion error and re-renders the view. When the user types `2`, the formatter returns `Integer.valueOf(2)`.

Shared formatters must be stateless or thread-safe. Never store per-request state in a formatter's fields.

### 7.3. Sharing a `FormattingConversionService`

In Spring MVC, `mvc:annotation-driven` can accept a custom `conversion-service`. Web Flow should also connect to the same conversion service via `flow-builder-services`.

Abbreviated configuration example:

```xml
<mvc:annotation-driven
    conversion-service="applicationConversionService" />

<bean id="applicationConversionService"
      class="com.example.config.ApplicationConversionServiceFactoryBean" />

<bean id="defaultConversionService"
      class="org.springframework.binding.convert.service.DefaultConversionService">
    <constructor-arg ref="applicationConversionService" />
</bean>

<webflow:flow-builder-services
    id="flowBuilderServices"
    conversion-service="defaultConversionService" />

<webflow:flow-registry
    id="flowRegistry"
    flow-builder-services="flowBuilderServices">
    <!-- Declare flow locations here. -->
</webflow:flow-registry>
```

`ApplicationConversionServiceFactoryBean` can extend `FormattingConversionServiceFactoryBean` and register formatters inside `installFormatters`:

```java
public class ApplicationConversionServiceFactoryBean
        extends FormattingConversionServiceFactoryBean {

    @Override
    protected void installFormatters(FormatterRegistry registry) {
        registry.addFormatter(new GuestCountFormatter());
        // Register other shared formatters.
    }
}
```

Exact class names and configuration must match your Spring/Web Flow version. The core idea is that **Spring MVC and Web Flow share parse/print rules**, avoiding situations where one screen accepts a format while the flow rejects it due to mismatched conversion services.

### 7.4. Date Formatting

Never assume every Spring version picks the same date format by default. Register a formatter matching your UI format, such as `dd/MM/yyyy`, and use the same formatter when printing values back out.

If the user enters an invalid date, keep the rejected value like `31/02/2026` so they can fix it. Never silently replace it with a default or today's date, as that masks input errors.

## 8. When Should an Input Field Remain a `String`?

You do not always have to convert a request parameter to a number/date immediately. If input has complex formatting rules or must preserve exact user phrasing for editing, the DTO can hold the field as a `String`:

```java
public class PaymentForm {

    private String amountText;

    public String getAmountText() {
        return amountText;
    }

    public void setAmountText(String amountText) {
        this.amountText = amountText;
    }
}
```

A dedicated validator or service then parses `amountText` by locale, checks syntax, and produces a typed monetary value. This is helpful when:

- Users enter locale-specific thousands/decimal separators.
- You want to retain intermediate formatting characters on the form.
- You need custom rule error messages instead of the default `typeMismatch`.

In return, your code must validate and parse before using the value. Never pass unvalidated strings into calculations or database writes.

For simple integer fields like guest count, using `Integer` with a conversion service is usually easier to manage. Choose `String` when input formatting itself is an important part of UX and must be processed deliberately.

## 9. Validation Should Not Erase Traces of Conversion Errors

Web Flow allows disabling model validation on a transition via `validate="false"`. That attribute **does not disable binding**. If a user enters `two` into an `Integer` field, conversion still fails and the flow still will not advance.

Example:

```xml
<transition on="continue"
            to="reviewBooking"
            validate="false" />
```

Here validation is skipped, yet view-to-model binding still executes. This is not a fix for conversion errors.

Setting `bind="false"` skips both binding and validation for that event. This suits Cancel or Back when you do not want to process fields containing errors:

```xml
<transition on="cancel"
            to="cancelled"
            bind="false"
            validate="false" />
```

Do not put `bind="false"` on Continue/Save buttons when the goal is to capture user input. When binding is disabled, new values are not applied to the model and binding errors are not raised.

## 10. Design Mistakes That Cause Values to Vanish

### 10.1. Recreating the Model on Every Render

Do not re-initialize `BookingForm` in `on-render` every time the view displays. `on-render` runs on the initial render and every re-render; if a factory creates a fresh object, valid data entered earlier can be overwritten.

Create the form when the flow starts or on first entry to the state, then keep the object in the right scope.

### 10.2. Returning a Default Value When Conversion Fails

A converter that catches errors and returns `0`, `null`, or a fallback value tricks the framework into thinking conversion succeeded. Rejected values and `typeMismatch` errors are then lost.

Let conversion fail with the appropriate exception, and handle messages in message bundles or validators per error type.

### 10.3. Rendering Model Properties Directly

Hand-rolled HTML reading `bookingForm.guestCount` may show stale values. Use binding-aware components or view integrations that expose rejected values and error state.

### 10.4. Displaying Only Generic Form-Level Errors

A top-of-page banner does not replace field-attached errors. Use field-specific errors so users find the exact input to fix.

### 10.5. Mismatched Converters Between MVC and Web Flow

Spring MVC might accept `1.234,50` while Web Flow only accepts `1234.50` if the two conversion services do not share formatters. Register shared conversion rules or test both request paths separately.

### 10.6. Binding Directly to Domain Entities

If the model is an entity with many properties, users can submit extra fields absent from the form. Declare `<binder>` to restrict bindable properties and prefer dedicated form DTOs.

## 11. Testing Rejected Values

A solid test verifies all three facts:

1. The flow does not transition states when conversion fails.
2. A binding error is recorded on the right field with an appropriate message.
3. The view re-renders the exact string the user submitted.

### 11.1. Test Matrix

| `guestCount` input | Conversion | State after POST | Redisplayed value |
| --- | --- | --- | --- |
| `2` | Succeeds | `reviewBooking` | `2` |
| `two` | `typeMismatch` | `editBooking` | `two` |
| `2.5` | `typeMismatch` for Integer | `editBooking` | `2.5` |
| Empty string | Required/binding error per config | `editBooking` | Empty box and appropriate error |
| `99` | Succeeds | Stays if validator caps guests | `99` and business error |

### 11.2. Flow Test Pseudocode

```text
launchFlow("booking")
assertCurrentState("editBooking")

submitEvent("continue", {
    guestCount: "two"
})

assertCurrentState("editBooking")
assertFieldError("guestCount", "typeMismatch")
assertRenderedFieldValue("guestCount", "two")
assertNotInvoked(bookingService, "confirm")

submitEvent("continue", {
    guestCount: "2"
})

assertCurrentState("reviewBooking")
assertModelValue("bookingForm.guestCount", 2)
```

This is pseudocode describing test goals, not runnable API calls verbatim. Use the flow test support matching your SWF version to signal events and inspect active states/messages; use HTTP integration tests to verify rendered HTML.

### 11.3. Testing via HTTP and Browser

With MockMvc or browser automation:

- Preserve the same HTTP session and continuation URL across requests.
- Send a POST containing `guestCount=two`.
- Confirm the response re-renders the form rather than redirecting to review.
- Verify the HTML input still contains `two`.
- Verify the error appears beside the `guestCount` field.
- Fix it to `2`, resubmit, and confirm the flow advances.

Do not assert only HTTP 200. A 200 response can still render the wrong value if the view reads the model property instead of the rejected value.

### 11.4. Testing Locale-Aware Formatters

If using locale-aware formatters, run tests under every supported locale:

| Locale | Input string | Expectation |
| --- | --- | --- |
| `vi-VN` | `2` | Parses to 2 |
| `en-US` | `2` | Parses to 2 |
| `vi-VN` | Date string in `dd/MM/yyyy` | Parses per registered format |
| `en-US` | Date string in `MM/dd/yyyy` | Parses per locale's registered format |
| Any locale | Invalid string | Rejected value preserved and error raised |

Do not test only `parse`. Also test `print`, because the view may use the formatter to redisplay valid model values after user edits.

## 12. Security When Redisplaying User Input

Rejected values are untrusted data because they originate from requests. When redisplaying them:

- Use tags/components that HTML-escape output.
- Never interpolate raw input into HTML or JavaScript.
- Limit input lengths and collection element counts.
- Never echo passwords, OTPs, tokens, or secrets.
- Restrict bindable properties using `<binder>`.
- Never treat successful conversion as proof of business validity.

If a user types `<script>` into a string field, the view must display it as escaped text. Being binding-aware does not guarantee safety in every context; check how your view technology encodes output.

## 13. Diagnostic Workflow When Values Disappear

When a user reports "I typed it in, but after the error the box was cleared," check in order:

1. Does `view-state` declare the right `model`?
2. Is the property name in `<binder>` spelled right and permitted to bind?
3. Did the request send the matching parameter name?
4. Did the conversion service record an error, or did a converter silently return a default?
5. Did the flow remain in the `view-state` after the binding error?
6. Was the model recreated or overwritten inside `on-render`?
7. Does the view use a binding-aware field component that reads rejected values?
8. Is the error message mapped properly from `typeMismatch`?
9. Is any JavaScript clearing inputs after the response renders?
10. If using Ajax, did the client replace the fragment containing the input with the latest HTML?

Log field names, error codes, and correlation IDs. Do not log full user-entered payloads if a field may contain sensitive info.

## 14. Practice Exercises

### Exercise 1 — Predict the Rendered Value

The model has `Integer guestCount = 3`. The user types `two` and submits. Binding fails.

**Question:** if the view reads `bookingForm.guestCount` directly, what might it display? Which value should take priority so the user can fix it?

**Answer:** the model may still hold `3`; the view must display the rejected value `two` alongside the `typeMismatch` error.

### Exercise 2 — Distinguish Conversion and Validation

The user types `99` into an `Integer` field, while business rules only permit 1 through 8.

**Answer:** conversion succeeds, then validation raises a range error. Because the model now holds `99`, the view can re-render `99` from the model with the validation message.

### Exercise 3 — Message Keys

The model class is `BookingForm`, property is `guestCount`, and the conversion error is `typeMismatch`.

**Hint:** add the specific key:

```properties
bookingForm.guestCount.typeMismatch=Please enter the guest count using digits.
```

You can also add the generic `typeMismatch` key as a fallback.

### Exercise 4 — Why Does Cancel Still Work When the Form Is Invalid?

The form has a badly formatted date field. The user wants to cancel instead of fixing it.

**Hint:** declare the Cancel transition with `bind="false"` and `validate="false"` so invalid input does not block exiting down the cancellation branch.

### Exercise 5 — Choose `String` or `Integer`?

An amount field accepts `1.250,50` in the Vietnamese locale and `1,250.50` in the US locale.

**Hint:** use `BigDecimal` with a locale-aware formatter, or keep a `String` in the form DTO and parse intentionally. Do not manually strip or swap separators with string operations without knowing the locale.

### Exercise 6 — Find the Cause of Lost Values

After each submit, `on-render` invokes a factory creating a new `BookingForm` and assigns it to `flowScope.bookingForm`.

**Answer:** the model is replaced on re-render, so entered data and binding context can be lost. Create the form only at flow start or when intentionally resetting—never on every error render.

## 15. Completion Criteria

- [ ] Distinguish model properties from rejected values.
- [ ] Explain why conversion failures keep Web Flow in the `view-state`.
- [ ] Use binding-aware inputs to re-render the value the user typed.
- [ ] Display `typeMismatch` errors beside the right field.
- [ ] Configure specific and fallback message bundles.
- [ ] Know how to register matching Converters/Formatters and share a conversion service.
- [ ] Distinguish conversion errors from validation errors.
- [ ] Understand the effects of `bind="false"` and `validate="false"`.
- [ ] Restrict bindable properties and escape output when rendering.
- [ ] Write tests verifying state, errors, rejected values, and subsequent valid submission.

## 16. Key Takeaways

- Request parameters are strings; Web Flow must convert them to the model property's type before assignment.
- When conversion fails, the model property does not receive the invalid string. Binding errors hold the rejected value so the view can redisplay it.
- If model binding fails, Web Flow does not transition; the current `view-state` re-renders so the user can fix the input.
- Use binding-aware field components; reading model properties directly can show old values instead of what the user just entered.
- `typeMismatch` is the standard error code for type conversion failures. Customize messages via `<model>.<field>.typeMismatch` and keep `typeMismatch` as a fallback.
- Spring Web Flow uses Spring type conversion/formatting; sharing formatters between Spring MVC and Web Flow keeps input rules consistent.
- Conversion errors occur before validation. Use validation for converted values that violate business rules.
- `validate="false"` skips validation while still binding; `bind="false"` skips both binding and validation for events like Cancel.
- Use DTOs and `<binder>` to restrict fields; escape rejected values on render and never echo secret data.

## References

- [Spring Web Flow 3.0 Reference Guide — Binding to a Model](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/)
- [Spring Web Flow 3.0 Reference Guide — Performing Type Conversion](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/)
- [Spring Web Flow 3.0 Reference Guide — Understanding System-generated Messages](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/)
- [Spring Framework Reference — Data Binding](https://docs.spring.io/spring-framework/reference/core/validation/data-binding.html)
- [Spring Framework Reference — JSP and Form Tags](https://docs.spring.io/spring-framework/reference/web/webmvc-view/mvc-jsp.html)
