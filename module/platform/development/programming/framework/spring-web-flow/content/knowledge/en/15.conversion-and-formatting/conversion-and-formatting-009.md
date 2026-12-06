# Error Reporting When Data Cannot Be Converted

Within the **Conversion and Formatting** chapter, this lesson shows how to handle situations where Spring Web Flow receives form input that cannot be converted into the model's target type. For instance, a user enters `31/02/2026` in a date field, types `abc` in a monetary field, or supplies a date format different from what the application expects. The goal is to keep the user on the right step, highlight the exact failing field, display an understandable error message, and let them correct the data.

Spring Web Flow manages states, events, and transitions of multi-step workflows; Spring Binding and Spring's ConversionService handle mapping request data onto the model and converting types. When binding fails, the flow must handle error messaging on the current view state rather than advancing with an invalid model. This is a key piece of integrating Spring MVC, form binding, and validation in the `SPRING_WEB_FLOW` module.

## 1. Distinguishing Conversion Errors from Validation Errors

Two error groups appear close together yet stem from different causes:

| Error type | Example | When detected |
| --- | --- | --- |
| Conversion/binding error | String `abc` cannot convert to `BigDecimal`; `31/02/2026` is not a valid date. | When binding request data onto model properties. |
| Validation error | Date `15/12/2026` converts cleanly to `LocalDate` but falls outside the booking window. | After data has been converted to the target type and checked against rules. |

For example, property `amount` has type `BigDecimal`. If the request sends `"abc"`, ConversionService cannot build a number and raises a binding error. If the request sends `"125000"` and converts successfully, yet the amount is below the business minimum, that is a validation error.

Never collapse both categories into a single generic message. Conversion errors need to explain the expected format; validation errors need to explain the business rule. Proper classification tells the user whether to fix their input syntax or adjust the value.

## 2. Declaring the Model and Binder in a View State

Suppose a booking flow has a `Booking` model with two properties: `startDate` of type `LocalDate` and `amount` of type `BigDecimal`:

```java
import java.math.BigDecimal;
import java.time.LocalDate;

public class Booking {
    private LocalDate startDate;
    private BigDecimal amount;

    public LocalDate getStartDate() {
        return startDate;
    }

    public void setStartDate(LocalDate startDate) {
        this.startDate = startDate;
    }

    public BigDecimal getAmount() {
        return amount;
    }

    public void setAmount(BigDecimal amount) {
        this.amount = amount;
    }
}
```

Declare the model and specify which properties are permitted to bind inside the flow:

```xml
<var name="booking" class="com.example.booking.Booking" />

<view-state id="editBooking" view="booking/edit" model="booking">
    <binder>
        <binding property="startDate" required="true" />
        <binding property="amount" required="true" />
    </binder>

    <transition on="submit" to="reviewBooking" />
</view-state>

<view-state id="reviewBooking" view="booking/review" />
```

The binder identifies which properties the form may update and can mark fields as required. When the user triggers the `submit` event, Web Flow binds request parameters onto the model. If any value fails to convert, a binding error is recorded and the view state can re-render for the user to correct; the flow must not advance to the review step with unbound invalid data.

Restricting the property list in the binder also prevents mass assignment onto internal fields like `status`, `ownerId`, or `approved`. Open binding only for data users are genuinely permitted to provide.

## 3. Displaying Errors Directly Next to Input Fields

In JSP, Spring Form tags bind to the model attribute and render errors by property path:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post" modelAttribute="booking">
    <div>
        <label for="startDate">Start date (dd/MM/yyyy)</label>
        <form:input path="startDate" id="startDate" />
        <form:errors path="startDate" cssClass="field-error" />
    </div>

    <div>
        <label for="amount">Amount</label>
        <form:input path="amount" id="amount" />
        <form:errors path="amount" cssClass="field-error" />
    </div>

    <form:errors path="*" cssClass="form-error" />
    <input type="hidden" name="_flowExecutionKey" value="${flowExecutionKey}" />
    <button type="submit" name="_eventId_submit" value="true">Continue</button>
</form:form>
```

`form:errors` with `path="startDate"` renders errors attached to the date field; `path="amount"` renders errors for the amount field. `path="*"` can display overall form-level errors. Never highlight a border red without an explanatory message; the message must state which format is accepted.

When re-rendering the view after a binding error, preserve what the user typed whenever possible. For an unconvertible date field, the model holds no valid `LocalDate` to display back through `form:input`; depending on your binding/view setup, verify that the original request value and error message remain in the binding result so users see their input and can edit it directly.

## 4. Configuring ConversionService for the Flow

Spring ConversionService supplies converters and formatters to convert values between request strings and Java types. You can register a `FormattingConversionServiceFactoryBean` and wire it into flow builder services:

```xml
<bean id="conversionService"
      class="org.springframework.format.support.FormattingConversionServiceFactoryBean">
    <property name="formatters">
        <set>
            <bean class="com.example.web.LocalDateFormatter" />
        </set>
    </property>
</bean>

<webflow:flow-builder-services id="flowBuilderServices"
                                conversion-service="conversionService" />

<webflow:flow-registry id="flowRegistry"
                       base-path="/WEB-INF/flows"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location-pattern value="/**/*-flow.xml" />
</webflow:flow-registry>
```

The registry uses flow builder services to build flows. When configuring a custom view factory or validator, declare them on `flow-builder-services` per your project's schema version. Ensure the flow registry actually references the builder services carrying your configured ConversionService; defining a bean without wiring it into the registry changes nothing at binding time.

In a Spring MVC project, MVC forms and flows can share conversion conventions if both are configured with the same ConversionService. Sharing ensures dates, monetary amounts, and enums follow identical rules on standard screens and across flow steps.

## 5. Using Formatting Annotations on the Model

For common types, Spring annotations can declare formatting directly on properties:

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.format.annotation.NumberFormat;

public class Booking {

    @DateTimeFormat(pattern = "dd/MM/yyyy")
    private LocalDate startDate;

    @NumberFormat(pattern = "#,##0.00")
    private BigDecimal amount;

    // getters and setters
}
```

`@DateTimeFormat` specifies the date string format for parsing and printing. `@NumberFormat` specifies number parsing/printing. These annotations must be supported by the `FormattingConversionService` active in the flow.

Pattern `dd/MM/yyyy` is a fixed format. If the application requires locale-sensitive formats, use a `Locale`-based formatter instead of hardcoding a pattern. Additionally, HTML `<input type="date">` fields typically submit values in ISO `yyyy-MM-dd`; when using that input type, converters must accept ISO rather than expecting `dd/MM/yyyy` from browsers.

## 6. Writing a Formatter to Control Parse and Print

When default formatting falls short, implement a `Formatter<T>`. A formatter has two jobs: `parse` turns user-entered strings into objects; `print` turns objects into strings for display.

```java
import java.text.ParseException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.FormatStyle;
import java.util.Locale;
import org.springframework.format.Formatter;

public class LocalDateFormatter implements Formatter<LocalDate> {

    @Override
    public LocalDate parse(String text, Locale locale) throws ParseException {
        DateTimeFormatter formatter = DateTimeFormatter
                .ofLocalizedDate(FormatStyle.SHORT)
                .withLocale(locale);
        try {
            return LocalDate.parse(text, formatter);
        } catch (DateTimeParseException ex) {
            ParseException parseException = new ParseException(
                    "Date does not match the format for the selected language.",
                    Math.max(ex.getErrorIndex(), 0));
            parseException.initCause(ex);
            throw parseException;
        }
    }

    @Override
    public String print(LocalDate value, Locale locale) {
        return DateTimeFormatter.ofLocalizedDate(FormatStyle.SHORT)
                .withLocale(locale)
                .format(value);
    }
}
```

`Formatter` receives `Locale`, enabling parsing and printing in the active language. When parsing fails, it throws `ParseException` with the underlying cause preserved; ConversionService uses this failure to produce a binding error. Never return a fallback date when parsing fails, or the user might inadvertently confirm a different date from what they typed.

If you only need to convert one type to another without locale formatting, register a `Converter<S,T>`. Converters should throw clear exceptions on invalid input. Use `Formatter` for UI input/display governed by locale rules; use `Converter` for general-purpose type conversion.

## 7. Writing Clear Error Messages with MessageSource

Spring Binding generates message codes for conversion failures. Codes are typically resolved from most specific to most general based on error type, object name, field name, and target type. For example, on model `booking`, field `startDate` of type `LocalDate`, you can define message tiers in `messages.properties`:

```properties
typeMismatch.booking.startDate=Start date must match dd/MM/yyyy format.
typeMismatch.startDate=Please enter a valid date in dd/MM/yyyy format.
typeMismatch.java.time.LocalDate=Invalid date value.
typeMismatch=Entered value is not in the expected format.
```

For the `amount` field:

```properties
typeMismatch.booking.amount=Amount must be a valid numeric value.
```

These keys illustrate Spring's standard message code convention; actual object names, field names, and target types must match your model and ConversionService. If messages fail to render, inspect the exact binding error codes and the `MessageSource` configured for MVC/Web Flow. Never assume every custom formatter failure yields the exact same code across versions.

A good message answers three things: which field failed, what format is expected, and a valid example. Avoid showing raw stack traces or Java exception class names to users.

## 8. Adding Business Errors After Successful Conversion

ConversionService only verifies that a string can convert to a Java type. It does not know whether the booking date falls within an allowed window or whether the amount meets a minimum threshold. After binding, a business validator must check those rules.

Example validator adding errors to `MessageContext`:

```java
import java.time.LocalDate;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public class BookingValidator {

    public void validate(Booking booking, MessageContext messages) {
        if (booking.getStartDate() != null
                && booking.getStartDate().isBefore(LocalDate.now())) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("startDate")
                    .code("booking.startDate.past")
                    .defaultText("Start date must be today or later.")
                    .build());
        }
    }
}
```

This message is a business error on a `LocalDate` that already converted cleanly. It differs from a `typeMismatch` error when a date string fails to parse. The flow can invoke the validator on submit per your project's validator configuration, allowing transitions to the next step only when no errors remain. If using built-in view-state validation, configure the validator on flow builder services and follow your running version's validation conventions.

For rules that must be re-checked right before confirmation—such as availability, current pricing, or booking permissions—the business service must still verify them again. Form validation never replaces checks at the persistence boundary.

## 9. Handling Conversion Errors in a Multi-Step Journey

A booking entry flow can be modeled as follows:

```xml
<view-state id="editBooking" view="booking/edit" model="booking">
    <binder>
        <binding property="startDate" required="true" />
        <binding property="amount" required="true" />
    </binder>
    <transition on="submit" to="reviewBooking" />
</view-state>

<view-state id="reviewBooking" view="booking/review">
    <transition on="confirm" to="complete" />
</view-state>

<end-state id="complete" view="booking/complete" />
```

Typical processing flow:

1. User opens `editBooking`; Web Flow exposes the `booking` model to the view.
2. User triggers the `submit` event with request parameters.
3. Binder converts `startDate` to `LocalDate` and `amount` to `BigDecimal`.
4. If conversion succeeds, configured validation runs and the flow can transition to `reviewBooking`.
5. If conversion fails, errors attach to the fields in message context/binding result; the entry view re-renders so the user can fix them.
6. After the user corrects and resubmits, the flow proceeds once data binds and passes validation.

If the application needs a dedicated branch for business failures, use a validator or a service returning named outcomes. Never add a generic `error` transition for conversion failures when the framework already keeps the user on the view state and binds errors to the right fields.

## 10. Testing Conversion and Error Messages

Tests should verify parsing, error messages, and flow behavior:

| Test layer | Case | Expected outcome |
| --- | --- | --- |
| Formatter unit test | Valid date for locale | Parses into exact `LocalDate`; `print` produces locale-formatted string. |
| Formatter unit test | Malformed or non-existent date | Throws `ParseException`; never returns a fallback date. |
| ConversionService test | Valid and invalid numeric strings | Converts properly or raises conversion failure. |
| Flow execution test | Submit invalid date to view state | Flow keeps user on entry view with field error. |
| Flow execution test | Submit valid date violating business rule | Conversion succeeds; validator creates a separate business error. |
| MVC integration test | Re-render form after error | Error appears on right field, right language, and user can edit input. |

A flow execution test can launch the flow with `MockExternalContext`, supply invalid request parameters, and resume execution. Assert the state remains `editBooking`, the message context contains errors, and `reviewBooking` has not been entered. Then submit valid inputs and confirm the flow advances normally.

For localized messages, run tests under at least two locales supported by the app. Do not merely assert that some message exists; assert the message text and expected input format shown to users. In MVC integration tests, inspect the actual rendered view, since message codes might be emitted properly while `MessageSource` or error tags are misconfigured.

## 11. Common Issues and Fixes

- **Date entered as `dd/MM/yyyy` while converter expects ISO:** align patterns across Formatter, annotations, and form instructions; double-check if using `input type="date"`.
- **Amounts use commas while parser expects dots:** configure locale and NumberFormatter consistently; never rewrite separators with ad-hoc string replacements.
- **Created a Formatter yet flow still uses default converter:** verify `conversion-service` attached to `flow-builder-services` on the active flow registry.
- **Errors only show at top of form:** use `form:errors` with the exact field path alongside an optional summary area.
- **UI displays raw `typeMismatch` code:** configure `MessageSource` with matching keys and verify actual object/field names.
- **Flow advances even when data fails to bind:** check how the view state handles events, binders, and validators; never ignore binding errors in custom actions.
- **Conversion errors look like business errors:** separate message codes from validation rules; explain the expected format distinctly.
- **Parse fails yet system populates a default value:** remove error-masking fallbacks; use defaults only when business rules explicitly define a field as optional.

## 12. Checklist Before Finalizing a Form

- Model uses proper Java types matching domain values, such as `LocalDate` and `BigDecimal`.
- Binder permits only the properties users are allowed to update.
- ConversionService/Formatter is registered and genuinely wired to the flow registry.
- Display format, parse format, and UI locale align consistently.
- Conversion errors attach to the right field with understandable messages.
- Validation errors are clearly separated from conversion errors.
- Flow never transitions forward when binding or validation fails.
- Unit tests, flow execution tests, and MVC integration tests cover both valid and invalid inputs.

When all these checks hold, users can correct mistakes directly on the entry step, while the flow advances only when the model holds valid typed values satisfying business rules. Consistent formatting and error reporting also ensure Spring MVC forms and Spring Web Flow journeys deliver a unified experience.
