# Type Conversion, Validation, and Messages on JSF Forms

In the **JSF Integration** chapter, a Spring Web Flow `view-state` can display a JavaServer Faces (JSF) page where users enter data, validate it, and emit an event to move to the next step. On that page, JSF converts request strings to Java types, runs validators, and displays error messages. Spring Web Flow handles navigation once JSF completes its request-processing lifecycle.

This lesson shows how to combine JSF's converters, validators, and messaging mechanisms with states, events, and transitions in **SPRING_WEB_FLOW**. We will build a reservation form with dates and guest counts, distinguish conversion errors from validation errors, display field-specific messages, handle the Cancel button, and test invalid-form behavior.

## 1. The role of JSF inside a view-state

Spring Web Flow manages the multi-step journey. JSF manages UI components and the form-processing lifecycle. With Spring Faces integration, a `view-state` can use a JSF page as its view:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="bookingForm">

    <var name="booking" class="com.example.BookingForm" />

    <view-state id="bookingForm" view="bookingForm.xhtml">
        <transition on="submit" to="reviewBooking" />
        <transition on="cancel" to="bookingCancelled" />
    </view-state>

    <view-state id="reviewBooking" view="reviewBooking.xhtml">
        <transition on="confirm" to="bookingConfirmed" />
        <transition on="edit" to="bookingForm" />
    </view-state>

    <end-state id="bookingConfirmed" />
    <end-state id="bookingCancelled" />
</flow>
~~~

In this example, the flow variable `booking` is placed in flow scope. With proper Spring Faces configuration, JSF Expression Language accesses it via `#{booking}`. `bookingForm.xhtml` renders the form and emits `submit` or `cancel`. The flow definition decides which state those events lead to.

Each piece has its own responsibility:

- **JSF component tree** holds UI component state, submitted user values, and per-input validity state.
- **Converter** turns request strings into Java types and Java values back into display strings.
- **Validator** checks converted values against data rules.
- **FacesMessage** records component-specific or global messages.
- **Spring Web Flow** continues the journey once JSF finishes processing and emits an appropriate navigation event.

JSF integration must be configured for your exact Spring Web Flow and JSF versions. The examples below illustrate the view and JSF lifecycle; XML namespaces and Jakarta/Javax packages must match your application runtime.

## 2. The JSF lifecycle decides when the flow transitions

A JSF form submit request passes through the main phases of the JSF lifecycle:

1. **Restore View**: restores the page's component tree.
2. **Apply Request Values**: reads request parameters and sets submitted values on components.
3. **Process Validations**: runs converters and validators.
4. **Update Model Values**: if data is valid, updates values on model beans.
5. **Invoke Application**: invokes the action of the triggered button or command.
6. **Render Response**: renders the response page.

Converters and validators run before the model is updated. If a field fails to convert or validate, JSF marks the component invalid, adds a `FacesMessage`, and jumps to Render Response. The model is not fully updated and normal navigation actions are not called.

This directly impacts Spring Web Flow: when JSF validation fails, the `submit` event is normally never sent to the flow executor. Consequently, the transition from `bookingForm` to `reviewBooking` does not run. The user stays on the form page and can fix inputs using the error messages.

~~~mermaid
flowchart TD
    A["User submits JSF form"] --> B["Restore View / Apply Request Values"]
    B --> C["Converter: string to Java type"]
    C --> D{"Conversion succeeded?"}
    D -->|"No"| E["Record FacesMessage"]
    D -->|"Yes"| F["Validator checks value"]
    F --> G{"Validation passed?"}
    G -->|"No"| E
    G -->|"Yes"| H["Update Model Values"]
    H --> I["Invoke Application: run action"]
    I --> J["Spring Faces fires flow event"]
    J --> K["Spring Web Flow picks transition"]
    E --> L["Render Response: show errors on form"]
~~~

Do not assume that declaring a transition in flow XML guarantees the form always changes state. Events are processed only after the request clears the required JSF phases. Staying on the form on validation failure is normal and usually what users expect.

## 3. Distinguishing conversion from validation

These two error types often appear side by side yet mean different things.

**Conversion** answers the question: can the user's submitted string be turned into the Java type required by the property?

Examples:

- `"3"` can convert to `Integer`.
- `"abc"` cannot convert to `Integer`.
- `"25/11/2026"` can convert to `Date` if the converter uses the matching pattern.
- `"2026-99-99"` is not a valid date.

**Validation** answers the question: does the converted value satisfy the application's rules?

Examples:

- Guest count `0` converts to `Integer`, yet violates the rule requiring at least one guest.
- End date converts to `Date`, yet must not precede start date.
- Guest name is already a valid string type, yet must not be blank.

| User input | Conversion | Validation | Result |
|---|---|---|---|
| `3` guests | Succeeds as `Integer` | Valid if within allowed range | Model can be updated |
| `0` guests | Succeeds as `Integer` | Invalid if minimum is 1 | Validation error displayed |
| `abc` guests | Fails to convert to `Integer` | Validator receives no new valid number | Conversion error displayed |
| `25/11/2026` | Succeeds with matching pattern | Checked against date rules | May be valid |
| `40/19/2026` | Date conversion fails | Never reaches business date checks | Conversion error displayed |

When debugging errors, check whether the failure is in the converter or validator. Never relax business rules to fix a formatting issue, and never use a validator to parse a string that cannot even convert to the target type.

## 4. Using built-in JSF converters

JSF provides standard converters for numbers and dates that can be declared directly in XHTML.

Reservation form example:

~~~xml
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml"
      xmlns:h="jakarta.faces.html"
      xmlns:f="jakarta.faces.core">
<h:head>
    <title>Reservation Information</title>
</h:head>
<h:body>
    <h:form id="bookingForm">

        <h:messages id="formMessages"
                    globalOnly="true"
                    layout="list" />

        <h:panelGrid columns="3">

            <h:outputLabel for="customerName"
                           value="Customer name" />
            <h:inputText id="customerName"
                         value="#{booking.customerName}"
                         required="true"
                         requiredMessage="Please enter the customer name."
                         maxlength="120" />
            <h:message for="customerName" />

            <h:outputLabel for="startDate"
                           value="Start date" />
            <h:inputText id="startDate"
                         value="#{booking.startDate}"
                         required="true"
                         requiredMessage="Please enter the start date."
                         converterMessage="Start date must follow dd/MM/yyyy format.">
                <f:convertDateTime pattern="dd/MM/yyyy" />
            </h:inputText>
            <h:message for="startDate" />

            <h:outputLabel for="endDate"
                           value="End date" />
            <h:inputText id="endDate"
                         value="#{booking.endDate}"
                         converterMessage="End date format is invalid.">
                <f:convertDateTime pattern="dd/MM/yyyy" />
            </h:inputText>
            <h:message for="endDate" />

            <h:outputLabel for="guests"
                           value="Guests" />
            <h:inputText id="guests"
                         value="#{booking.guests}"
                         required="true"
                         requiredMessage="Please enter the number of guests."
                         converterMessage="Guests must be an integer."
                         validatorMessage="Guests must be between 1 and 8.">
                <f:convertNumber integerOnly="true"
                                 groupingUsed="false" />
                <f:validateLongRange minimum="1" maximum="8" />
            </h:inputText>
            <h:message for="guests" />

        </h:panelGrid>

        <h:commandButton id="submit"
                         value="Validate and Continue"
                         action="submit" />

        <h:commandButton id="cancel"
                         value="Cancel"
                         action="cancel"
                         immediate="true" />

    </h:form>
</h:body>
</html>
~~~

This example uses modern Jakarta Faces namespaces. For legacy JSF apps, use URIs matching your version, such as `http://xmlns.jcp.org/jsf/html` and `http://xmlns.jcp.org/jsf/core`.

Converters used:

- `f:convertDateTime` converts date strings matching `dd/MM/yyyy` into the model's date type.
- `f:convertNumber` converts numeric strings into the property's numeric type.
- `f:validateLongRange` checks that guests is between 1 and 8.

Attributes `required`, `converterMessage`, and `validatorMessage` let you customize messages right on the component. `h:message` shows errors for one field; `h:messages` shows global messages or all messages depending on configuration.

Java property types must be compatible with their converters. For instance, `startDate` and `endDate` can use `java.util.Date`; `guests` can use `Integer`. If the model uses `LocalDate` or a custom domain type, use a converter compatible with that type or write a custom converter.

## 5. Constraining lengths and ranges with built-in validators

JSF includes standard validators for simple rules:

~~~xml
<h:inputText id="customerName"
             value="#{booking.customerName}"
             required="true">
    <f:validateLength minimum="2" maximum="120" />
</h:inputText>

<h:inputText id="guests"
             value="#{booking.guests}">
    <f:convertNumber integerOnly="true" />
    <f:validateLongRange minimum="1" maximum="8" />
</h:inputText>
~~~

Common validators:

| Tag | Purpose |
|---|---|
| `f:validateLength` | Constrains string length |
| `f:validateLongRange` | Constrains integer values to a range |
| `f:validateDoubleRange` | Constrains floating-point values to a range |
| `f:validateRegex` | Matches strings against a regular expression in supporting JSF versions |
| `f:validateBean` | Triggers Bean Validation constraints as configured |

`required` checks whether the component has a non-empty value. `validateLength` checks length. `validateLongRange` checks numeric bounds. Choose the validator matching the data semantics rather than writing a complex regex for every rule.

If a numeric field accepts decimals, the converter must produce an appropriate decimal type and the validator must use a matching range. Do not use `Integer` for monetary amounts or fractional rates.

## 6. Creating a custom Converter for domain-specific types

A custom converter fits types whose formatting or parsing rules are not handled by standard converters. For example, a room code looks like `R-102` and must convert to a `RoomCode` object.

With JSF supporting generic `Converter`:

~~~java
import jakarta.faces.component.UIComponent;
import jakarta.faces.context.FacesContext;
import jakarta.faces.convert.Converter;
import jakarta.faces.convert.ConverterException;
import jakarta.faces.application.FacesMessage;
import jakarta.faces.convert.FacesConverter;

@FacesConverter(forClass = RoomCode.class)
public class RoomCodeConverter implements Converter<RoomCode> {

    @Override
    public RoomCode getAsObject(
            FacesContext context,
            UIComponent component,
            String value) {

        if (value == null || value.trim().isEmpty()) {
            return null;
        }

        try {
            return RoomCode.parse(value.trim());
        } catch (IllegalArgumentException ex) {
            FacesMessage message = new FacesMessage(
                FacesMessage.SEVERITY_ERROR,
                "Invalid room code.",
                "Enter a code in the format R-102."
            );
            throw new ConverterException(message);
        }
    }

    @Override
    public String getAsString(
            FacesContext context,
            UIComponent component,
            RoomCode value) {

        return value == null ? "" : value.toString();
    }
}
~~~

The two methods are inverses of each other:

- `getAsObject` takes a request string and builds a Java object.
- `getAsString` turns a Java object into a string for component rendering.

A converter should not query repositories or run complex business logic. If conversion would require data lookups, prefer parsing a simple identifier and letting a service validate the record after the form is valid. This keeps converters reusable and prevents unexpected queries inside the JSF lifecycle.

In older JSF versions with non-generic `Converter`, method parameter and return types differ. Packages also differ between `javax.faces` and `jakarta.faces`. Write against the exact API of your deployment version.

## 7. Creating a custom Validator for single-field rules

When a rule cannot be expressed with built-in validators, create a custom `Validator`. For example, guest count must be between 1 and 8 for a particular reservation rule.

~~~java
import jakarta.faces.application.FacesMessage;
import jakarta.faces.component.UIComponent;
import jakarta.faces.context.FacesContext;
import jakarta.faces.validator.FacesValidator;
import jakarta.faces.validator.Validator;
import jakarta.faces.validator.ValidatorException;

@FacesValidator("guestCountValidator")
public class GuestCountValidator implements Validator<Integer> {

    @Override
    public void validate(
            FacesContext context,
            UIComponent component,
            Integer value) throws ValidatorException {

        if (value == null) {
            return;
        }

        if (value < 1 || value > 8) {
            FacesMessage message = new FacesMessage(
                FacesMessage.SEVERITY_ERROR,
                "Invalid guest count.",
                "A reservation must have between 1 and 8 guests."
            );
            throw new ValidatorException(message);
        }
    }
}
~~~

Attach the validator to the component:

~~~xml
<h:inputText id="guests"
             value="#{booking.guests}">
    <f:convertNumber integerOnly="true" />
    <f:validator validatorId="guestCountValidator" />
</h:inputText>
<h:message for="guests" />
~~~

When the validator detects an error, it throws a `ValidatorException` wrapping a `FacesMessage`. JSF attaches the message to the component and stops before updating the model as a valid request.

Component-level validators should focus on that single field's value. Do not cram cross-field checks or database queries into a small field validator. Multi-value rules fit better in class-level Bean Validation or business services.

## 8. Validating relationships across multiple fields

Some rules compare multiple properties, such as end date must not precede start date. A validator attached solely to `endDate` does not always have clean access to the entire model, especially when component ordering or model update timing varies.

You can use Bean Validation with a class-level constraint. Example custom annotation:

~~~java
import java.lang.annotation.ElementType;
import java.lang.annotation.Retention;
import java.lang.annotation.RetentionPolicy;
import java.lang.annotation.Target;
import jakarta.validation.Constraint;
import jakarta.validation.Payload;

@Target(ElementType.TYPE)
@Retention(RetentionPolicy.RUNTIME)
@Constraint(validatedBy = BookingDateRangeValidator.class)
public @interface ValidBookingDateRange {
    String message() default "End date must be on or after start date.";
    Class<?>[] groups() default {};
    Class<? extends Payload>[] payload() default {};
}
~~~

Class-level validator:

~~~java
import jakarta.validation.ConstraintValidator;
import jakarta.validation.ConstraintValidatorContext;

public class BookingDateRangeValidator
        implements ConstraintValidator<ValidBookingDateRange, BookingForm> {

    @Override
    public boolean isValid(
            BookingForm booking,
            ConstraintValidatorContext context) {

        if (booking == null
                || booking.getStartDate() == null
                || booking.getEndDate() == null) {
            return true;
        }

        return !booking.getEndDate().before(booking.getStartDate());
    }
}
~~~

Apply the constraint to the model:

~~~java
import java.util.Date;

@ValidBookingDateRange
public class BookingForm {
    private Date startDate;
    private Date endDate;

    // Getters and setters
}
~~~

When JSF integrates Bean Validation and validates the bean, class-level constraints can verify relationships between fields. Check your Bean Validation provider setup and how JSF triggers bean validation in the application. For class-level errors, messages are normally global; to attach one next to a specific field, customize `ConstraintValidatorContext` with a property node path.

Never rely on UI checks as the sole safeguard. Services must still re-validate dates and business rules before saving or confirming a reservation.

## 9. Displaying FacesMessage in the right place

JSF stores messages in the active request's `FacesContext`. Messages can be rendered in two main ways:

- `h:message` with `for` pointing to an input's client ID for field-specific errors.
- `h:messages` displaying multiple form messages or global messages.

Example:

~~~xml
<h:form id="bookingForm">
    <h:messages id="summary"
                globalOnly="true"
                layout="list"
                styleClass="error-summary" />

    <h:outputLabel for="email" value="Email" />
    <h:inputText id="email"
                 value="#{booking.email}"
                 required="true"
                 requiredMessage="Please enter an email."
                 validatorMessage="Invalid email format.">
        <f:validateRegex pattern="^[^@\s]+@[^@\s]+\.[^@\s]+$" />
    </h:inputText>
    <h:message for="email" styleClass="field-error" />
</h:form>
~~~

Messages tied to `email` appear next to that input. Messages not tied to a specific component appear in `h:messages globalOnly="true"`.

Never communicate errors solely through color or icons. Use clear text placed near the relevant field and ensure assistive technologies can read it. When multiple errors occur, a summary at the top of the form helps users see everything that needs attention.

### Creating messages from code

When an action or listener needs to add a user message, use `FacesContext`:

~~~java
FacesContext.getCurrentInstance().addMessage(
    null,
    new FacesMessage(
        FacesMessage.SEVERITY_INFO,
        "Draft saved.",
        null
    )
);
~~~

The first parameter is the client ID. `null` creates a global message; to target a component, pass its client ID. Severity levels include `INFO`, `WARN`, `ERROR`, and `FATAL`.

`FacesMessage` lives in the current JSF request. If the application redirects to a new request, do not assume messages survive automatically. For post-redirect notices, use JSF or MVC flash mechanisms depending on the target; if transitioning to another view within the same flow execution, check how your integration preserves messages.

## 10. Combining Bean Validation with JSF forms

Bean Validation keeps rules close to the model so they can be reused outside JSF. Example:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public class BookingForm {

    @NotBlank(message = "Please enter the customer name.")
    @Size(max = 120, message = "Name cannot exceed 120 characters.")
    private String customerName;

    @NotNull(message = "Please enter the number of guests.")
    @Min(value = 1, message = "Minimum number of guests is 1.")
    @Max(value = 8, message = "Maximum number of guests is 8.")
    private Integer guests;

    private Date startDate;
    private Date endDate;

    // Getters and setters
}
~~~

When a Bean Validation provider is installed and integrated with JSF, constraints run during Process Validations. You can use `f:validateBean` to control bean validation per component or form depending on the JSF version.

Example:

~~~xml
<h:form id="bookingForm">
    <f:validateBean>
        <h:inputText id="customerName"
                     value="#{booking.customerName}" />
        <h:inputText id="guests"
                     value="#{booking.guests}">
            <f:convertNumber integerOnly="true" />
        </h:inputText>
    </f:validateBean>
</h:form>
~~~

Avoid declaring the exact same rule in too many places without reason. Using both `f:validateLongRange` and `@Min`/`@Max` with different messages can show duplicate errors to users. Pick one authoritative place for each rule and test execution order.

Bean Validation fits model-level data constraints. Rules that query system state, check permissions, or confirm transactions still belong in business services.

## 11. Why do validation errors block Spring Web Flow transitions?

Suppose a `view-state` defines a transition:

~~~xml
<view-state id="bookingForm" view="bookingForm.xhtml">
    <transition on="submit" to="reviewBooking" />
</view-state>
~~~

The JSF button emits action outcome `submit`:

~~~xml
<h:commandButton value="Continue" action="submit" />
~~~

In a Spring Faces setup with flow navigation wired, action outcomes map to flow events. However, JSF invokes the action only when prior lifecycle phases succeed. If a converter or validator fails, JSF jumps to Render Response and re-renders the form. The `submit` event never fires, so the transition does not run.

This prevents the flow from entering `reviewBooking` before the model holds valid data. The user stays on `bookingForm`, sees the messages, and can correct inputs.

Do not invoke the flow executor manually from inside a validator to force a state transition. Validators are responsible for checking data and reporting errors; navigation should happen through JSF actions/events and Spring Faces integration.

## 12. Handling the Cancel button when the form has errors

A common issue: the user types an invalid date and then clicks Cancel. If the Cancel button undergoes full validation, the invalid date can block the `cancel` action from running. The user gets trapped on the form despite trying to leave.

Set `immediate="true"` on the Cancel command component so its action processes early in the JSF lifecycle:

~~~xml
<h:commandButton value="Cancel"
                 action="cancel"
                 immediate="true" />
~~~

In the flow definition, the cancel transition only needs to declare the event and target state:

~~~xml
<view-state id="bookingForm" view="bookingForm.xhtml">
    <transition on="submit" to="reviewBooking" />

    <transition on="cancel" to="bookingCancelled" />
</view-state>
~~~

In JSF views, the primary way to prevent normal converters/validators from blocking Cancel is `immediate` on the command component. Distinguish the two layers:

- `immediate` on a JSF command component moves the action event to an early JSF lifecycle phase, before inputs run normal validation and model updates.
- `bind` and `validate` on a Spring Web Flow transition control Web Flow's own binder/validator in view technologies that use that mechanism. They do not turn off JSF component converters or validators.

Do not treat `immediate="true"` and `validate="false"` as interchangeable. On a JSF view, setting `validate="false"` on a Web Flow transition alone does not disable JSF validation. Conversely, `immediate="true"` skips updating the model from newly edited form fields. That is usually right for Cancel, yet inappropriate if a button must preserve recent edits.

Test the Cancel button on both a form with a conversion error and a form with a validation error to confirm the `cancel` event still fires and unconfirmed edits are not persisted accidentally.

## 13. Messages after state transitions or redirects

There are three distinct situations:

1. **Staying on the same view due to validation errors**: `FacesMessage` renders in the current JSF response.
2. **Moving to another `view-state` inside the flow**: data and messages must follow the JSF/Spring Faces integration and flow view lifecycle. Do not assume every `FacesMessage` survives every navigation step.
3. **Root flow ends and redirects to a standalone MVC or JSF page**: messages in the previous request's `FacesContext` do not automatically carry over to the new request.

If the destination is a JSF page and you want to use JSF's flash mechanism, store the notice before redirecting:

~~~java
FacesContext context = FacesContext.getCurrentInstance();

context.getExternalContext()
       .getFlash()
       .put("notice", "Reservation confirmed.");
~~~

The target JSF page can read flash scope as supported by the JSF version. If the target is Spring MVC, use MVC `FlashMap`. If data needs to survive across multiple flow states, use the appropriate Spring Web Flow scope or persist business results durably.

Do not confuse JSF Flash, Spring Web Flow flash scope, and Spring MVC `FlashMap`. They have distinct APIs and lifecycles even though all serve short-lived data needs.

## 14. Localizing messages and improving error recovery

Messages should be written in the user's language and explain how to fix the issue. Avoid generic phrases like "Conversion Error" or "Validation Error".

Use a message bundle in JSF configuration to manage locale-specific messages:

~~~xml
<application>
    <message-bundle>com.example.i18n.messages</message-bundle>
</application>
~~~

In the resource bundle file, define messages under standard JSF keys or application keys. Default converter/validator keys can differ between `javax` and `jakarta` namespaces and across JSF versions; verify against your running runtime. For application-specific rules, configure keys on Bean Validation annotations or custom validators.

A helpful error message should state:

- Which field needs fixing.
- What values are accepted.
- Expected format, if applicable.
- Concrete bounds, if checking numeric ranges or lengths.

For example, "Start date must follow dd/MM/yyyy format" is far more actionable than "Invalid date." For guest counts, "Guests must be between 1 and 8" beats "Value out of range."

## 15. Testing converters, validators, and flow navigation

Test each layer individually as well as the integrated lifecycle end to end.

| Test group | Case | Expected outcome |
|---|---|---|
| Number converter | Enter valid integer | Produces matching `Integer` value |
| Number converter | Enter letters in numeric field | Conversion message shown; model does not receive invalid value |
| Date converter | Enter date matching pattern | Converts to expected `Date` |
| Date converter | Enter malformed date | Conversion error shown next to field |
| Range validator | Enter `0` or `9` guests | Validation message shown |
| Length validator | Name exceeds max length | Form is rejected |
| Multi-field validator | End date before start date | Appropriate message shown for date-order error |
| JSF action | Valid form + click Submit | Action emits event and flow moves to `reviewBooking` |
| JSF action | Invalid form + click Submit | Action does not run; flow stays on `bookingForm` |
| Cancel button | Form has errors + click Cancel | `cancel` event handled per config |
| Message rendering | Field and global errors | `h:message`/`h:messages` render in expected places |
| Redirect | Flow ends and redirects to new request | Notice transferred via appropriate flash mechanism if needed |

An end-to-end test scenario can execute:

1. Launch the `booking` flow and open the `bookingForm` JSF page.
2. Submit a non-numeric string in `guests`.
3. Verify JSF displays a conversion error and the flow does not change state.
4. Enter `0` guests and submit.
5. Verify conversion succeeds while the validator rejects it.
6. Enter valid guest count and properly formatted dates.
7. Submit the form and verify the action emits `submit`.
8. Verify the flow transitions to `reviewBooking`.
9. Go back to the form, enter an invalid value, and click Cancel.
10. Verify `cancel` still succeeds as designed and unconfirmed edits are not applied.

## 16. Common design mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using a validator to parse malformed strings | Conversion already failed before the validator receives typed data | Create or configure the right converter |
| Using only a converter without validating | Value converts yet violates business rules | Add the appropriate validator |
| Displaying all errors in one place | Users struggle to see which field needs fixing | Use per-component `h:message` and `h:messages` for global errors |
| Assuming flow transitions always run on click | JSF validation can block the action before navigation | Check lifecycle and event mapping |
| Using `immediate` on every button | Skips required steps and leaves model un-updated | Reserve for actions like Cancel when needed |
| Using `FacesMessage` then redirecting without flash | Message vanishes on the next request | Use JSF Flash or MVC `FlashMap` based on target view |
| Putting authorization checks inside validators | Security rules couple to UI and can be bypassed on other paths | Enforce authorization in services |
| Skipping server-side business re-validation | Crafted requests can bypass JSF | Re-validate in services before critical operations |
| Mixing `javax` and `jakarta` APIs | Compile failures or classloading errors | Align packages with JSF/Spring versions |

## 17. Practice: completing the JSF reservation form

Build a reservation form with customer name, start date, end date, and guest count.

1. Declare the `booking` variable in flow scope and display the form via `view-state` `bookingForm`.
2. Create JSF inputs for each model property.
3. Use `f:convertDateTime` for dates and `f:convertNumber` for guest count.
4. Use `required`, `f:validateLength`, and `f:validateLongRange` for basic rules.
5. Create a custom validator for a single-field custom rule.
6. Create a class-level constraint or service check for start-date/end-date ordering.
7. Show field errors with `h:message` and global errors with `h:messages`.
8. Configure the Submit button to emit `submit` leading to `reviewBooking`.
9. Configure the Cancel button with `immediate` when JSF validation must be bypassed; do not rely on Web Flow's `bind`/`validate` to disable JSF's lifecycle.
10. Test malformed input, well-typed yet invalid input, and valid input.
11. Confirm JSF updates the model and emits navigation events only when required steps succeed.
12. Test the confirmation service to verify business-layer checks still run.

After practicing, answer for yourself:

- In which JSF lifecycle phases do converters and validators run?
- Why do conversion or validation errors stop the submit action from running?
- When should you use `f:convertDateTime` versus a custom `Converter`?
- Why do cross-field rules usually belong in class-level validation?
- How does `h:message` differ from `h:messages`?
- What effect does `immediate="true"` on a command component have on the Cancel button?
- Why must services still validate data after JSF validation succeeds?
- Do `FacesMessage` instances automatically survive a redirect?

## 18. Summary

In a JSF form, converters turn request strings into Java types; validators check converted values; `FacesMessage` provides user feedback. JSF executes these steps before updating the model and invoking actions. When conversion or validation fails, the form re-renders with messages and Spring Web Flow state-transition events usually do not fire.

Use built-in converters and validators for simple rules, build custom component converters/validators when needed, and use Bean Validation for model constraints. Place field errors next to inputs with `h:message`, summarize global errors with `h:messages`, and handle the Cancel button separately if validation should be bypassed. Finally, always keep business checks and authorization in services. Coordinating these pieces gives JSF integration in **SPRING_WEB_FLOW** a clear lifecycle, understandable feedback, and navigation that triggers only when data meets every requirement.
