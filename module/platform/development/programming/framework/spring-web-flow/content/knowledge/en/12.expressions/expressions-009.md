# messageContext, resourceBundle, and Localized Data

A multi-step flow often needs to give the user several kinds of feedback: input errors, warnings, success notices, or instructional text in the active language. Hardcoding prose directly inside actions or flow XML makes text hard to change and hard to localize across multiple locales. Spring Web Flow provides two helpful expression variables for this work: `messageContext` for recording and retrieving messages during a flow execution, and `resourceBundle` for looking up localized content.

These two variables serve different purposes. `messageContext` manages messages generated while the flow runs, typically attached to a form field or to the entire screen. `resourceBundle` supplies localized text for the current locale from message bundles. Combining them with validation and data binding lets a flow display consistent messages without mixing presentation text into business rules.

## 1. Why Are Message Context and Message Bundles Needed?

Suppose a user books a hotel room across room selection, detail entry, and confirmation steps. During detail entry, the check-in date may be invalid; at confirmation, the room may just have been booked by someone else; upon completion, the application needs to show a confirmation code. These are distinct outcomes that must be presented appropriately in context.

If an action hardcodes a string like `"Invalid check-in date"`, translating the application to English or another language becomes difficult. If a validator merely returns `false`, the view has no idea which field failed or what message to display. A stable message code solves both problems: the code carries the meaning, while message bundles determine the wording per locale.

| Component | Responsibility | Example |
|---|---|---|
| `MessageContext` | Records, categorizes, and provides messages within a flow execution | Error attached to `checkinDate`, booking success notice |
| `MessageBuilder` | Builds a `MessageResolver` with severity, source, code, arguments, and default text | Creates error `booking.checkinDate.notFuture` |
| `MessageSource` / message bundle | Looks up text by code and locale | Returns Vietnamese or English sentence for the same code |
| `resourceBundle` | EL variable to access message resources from flows or views | Reads `booking.confirmed` in flow XML |

Spring Web Flow integrates `MessageContext` with view rendering. Messages can be rendered by views and preserved across redirects of a flow execution. Common message severities include `info`, `warning`, and `error`.

## 2. What Is `messageContext`?

`messageContext` is an implicit variable provided by Spring Web Flow inside flow expressions. It represents the message repository for the current execution. Messages can be added directly in Java via `MessageContext`, or the variable can be passed to a validator from a flow expression.

A message can be attached to:

- **A data field:** `source` is the property name, such as `checkinDate`. Views can display the error right beside that field.
- **The entire screen:** no `source` specified. Usually used for success notices or global errors.
- **A severity level:** info, warning, or error so the view can style it appropriately.

`MessageContext` provides operations such as `addMessage`, `getAllMessages`, `getMessagesBySource`, `getMessagesByCriteria`, `hasErrorMessages`, and `clearMessages`. Applications usually call `addMessage` inside validators; views or orchestration components can inspect messages by source or severity when needed.

## 3. Creating Messages with `MessageBuilder`

`MessageBuilder` lets you construct messages fluently. A message can carry severity, source, lookup code, arguments, and fallback text if the code is missing from the bundle.

Example adding an error bound to the check-in date field:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public class BookingRules {

    public void checkDates(Booking booking, MessageContext messages) {
        if (booking.getCheckinDate() == null) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("checkinDate")
                    .code("booking.checkinDate.required")
                    .defaultText("Please enter a check-in date.")
                    .build());
        }
    }
}
```

Parts of this example:

- `error()` marks the message as an error.
- `source("checkinDate")` associates the message with the model property.
- `code(...)` specifies the lookup key in the message bundle.
- `defaultText(...)` supplies fallback text if no translation exists for the code.
- `build()` creates a `MessageResolver` for `MessageContext` to add to the context.

You can add a global message without specifying a source:

```java
public void addConfirmationMessage(Booking booking, MessageContext messages) {
    messages.addMessage(new MessageBuilder()
            .info()
            .code("booking.confirmed")
            .arg(booking.getConfirmationNumber())
            .defaultText("Booking successful. Confirmation code: {0}")
            .build());
}
```

In a message bundle, the `{0}` placeholder receives the first argument. Multiple arguments can be passed with `arg(...)` or `args(...)`. When an argument itself is a resolvable message needing localization, the API provides `resolvableArg(...)` and `resolvableArgs(...)`.

Avoid building messages by concatenating pre-translated sentence fragments in Java. Keep whole sentences intact in the bundle and pass variable parts through arguments. This allows grammar and word order to vary naturally across languages.

## 4. Using messageContext in view-state Validation

Spring Web Flow has a convention for automatically invoking a validator for the model declared on a `view-state`. Given model expression `booking`, the framework looks for a matching validator bean, typically named `bookingValidator`. The validator can declare state-specific methods such as `validateEnterBookingDetails`, accepting the model and `ValidationContext`.

Example:

```java
import java.time.LocalDate;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.ValidationContext;

@Component
public class BookingValidator {

    public void validateEnterBookingDetails(
            Booking booking, ValidationContext context) {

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

        if (booking.getCheckoutDate() == null
                || booking.getCheckinDate() == null
                || !booking.getCheckoutDate().isAfter(booking.getCheckinDate())) {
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

In this example, `ValidationContext` provides `MessageContext` so the validator can record errors. When a `view-state` transition fires and the model requires validation, Spring Web Flow automatically calls the convention-named method `validate${stateId}`. If error messages are added, the flow keeps the user on the view to fix the data. The validator must be registered as a Spring bean; using `@Component` is a common approach when component scanning is configured.

Declaring a `view-state` with a model and required bindings:

```xml
<view-state id="enterBookingDetails" model="booking">
    <binder>
        <binding property="checkinDate" required="true" />
        <binding property="checkoutDate" required="true" />
    </binder>
    <transition on="proceed" to="reviewBooking" />
    <transition on="back" to="chooseRoom" validate="false" />
</view-state>
```

Here, the `proceed` event runs validation by convention. The `back` event can still bind data while skipping model validation thanks to `validate="false"`, suited when the user merely wants to return to the previous step. Consider business requirements separately: skipping view validation must never mean skipping authorization or business rules on critical actions.

In addition to state-specific methods, a validator can define a default `validate(...)` method for the model. If both a default method and a state-specific method exist, the state-specific method runs first, followed by the default method. This is helpful when combining shared checks with screen-specific checks.

## 5. Looking Up Message Bundles with `resourceBundle`

`resourceBundle` is an implicit EL variable used to access message resources. It can be used in flow expressions to retrieve text by code:

```xml
<action-state id="prepareConfirmation">
    <set name="flashScope.notice" value="resourceBundle['booking.confirmed']" />
    <transition to="bookingConfirmed" />
</action-state>
```

In JSF views, resources can also be accessed via EL:

```xml
<h:outputText value="#{resourceBundle['booking.confirmed']}" />
```

With Spring MVC views using the Spring tag library, `spring:message` can retrieve messages from the application's configured `MessageSource`:

```jsp
<spring:message code="booking.confirmed" />
```

`resourceBundle` is convenient when you need to fetch a message in a flow expression or view. `messageContext` fits when generating messages from processing outcomes, binding messages to fields, and assigning severities. Do not confuse the two variables: one is the context holding execution messages, and the other is a lookup mechanism for resource text.

## 6. Organizing Message Bundles by Flow and Locale

Spring Web Flow supports dedicated message bundles per flow. By convention, place `messages.properties` in the directory containing the flow definition. Create an additional file for each supported locale. Example:

```text
WEB-INF/
  flows/
    booking/
      booking-flow.xml
      messages.properties
      messages_vi.properties
      messages_en.properties
      messages_vi_VN.properties
```

`messages.properties` is the default bundle. Locale files supply corresponding translations, such as `messages_vi.properties` for Vietnamese and `messages_en.properties` for English. If regional variants must be distinguished, use full names like `messages_vi_VN.properties`. Bundle selection depends on the active locale and the fallback rules of the resource bundle mechanism.

Example default bundle content:

```properties
# messages.properties
booking.title=Hotel booking
booking.checkinDate.required=Enter a check-in date.
booking.checkinDate.notFuture=Check-in date must be in the future.
booking.checkoutDate.afterCheckin=Check-out date must be after check-in date.
booking.confirmed=Your booking is confirmed. Reference: {0}
booking.checkinDate.typeMismatch=Enter the check-in date in the required format.
typeMismatch=The {0} field has an invalid value.
```

Vietnamese bundle content:

```properties
# messages_vi.properties
booking.title=Đặt phòng khách sạn
booking.checkinDate.required=Vui lòng nhập ngày nhận phòng.
booking.checkinDate.notFuture=Ngày nhận phòng phải sau ngày hiện tại.
booking.checkoutDate.afterCheckin=Ngày trả phòng phải sau ngày nhận phòng.
booking.confirmed=Đặt phòng thành công. Mã xác nhận: {0}
booking.checkinDate.typeMismatch=Ngày nhận phòng không đúng định dạng yêu cầu.
typeMismatch=Trường {0} có giá trị không hợp lệ.
```

Both bundles share the same message codes while each locale has its own text. If a flow shares many messages with other flows, you can also configure an application-wide `MessageSource`. For resources specific to one journey, keeping bundles in the flow directory keeps text close to the flow that uses it and reduces key collisions.

## 7. How Is the Locale Selected?

A message resolver needs a `MessageSource` and the current locale to resolve messages. In a Spring MVC application, the request's locale is typically determined by the application's locale resolver configuration, such as based on the `Accept-Language` header, cookie, or session. Configuration must ensure the locale applies consistently as the user moves across flow requests.

For example, if the current locale is `vi`, the code `booking.confirmed` is looked up in the Vietnamese bundle first per locale rules. If no matching translation exists, the resource bundle mechanism can fall back to the default bundle. Always maintain `messages.properties` as a fallback and test all locales the application actually supports.

If users are allowed to switch languages mid-flow, ensure the new locale applies to subsequent requests. Avoid saving already-translated sentences into flow scope prematurely if the text should reflect the current locale on every render. Usually, storing the code plus arguments and resolving the message at render time is far more flexible.

For a shared Spring `MessageSource`, declare the basename and encoding explicitly. Java configuration example:

```java
import org.springframework.context.MessageSource;
import org.springframework.context.support.ResourceBundleMessageSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class MessageConfiguration {

    @Bean
    public MessageSource messageSource() {
        ResourceBundleMessageSource source = new ResourceBundleMessageSource();
        source.setBasename("i18n/messages");
        source.setDefaultEncoding("UTF-8");
        return source;
    }
}
```

In this example, basename `i18n/messages` maps to classpath bundles such as `i18n/messages.properties` and `i18n/messages_vi.properties`. This configures shared application messages; flow-specific bundles still reside in flow directories per Spring Web Flow convention. If your application already has a `MessageSource` provided by Spring Boot or XML configuration, add basenames and encoding to the existing configuration rather than creating competing beans.

## 8. Messages Auto-Generated from Data Binding and Type Conversion

Spring Web Flow can generate messages when binding request data onto a model. For instance, property `checkinDate` has a date type, yet the user enters an unconvertible string. The framework records a conversion error and looks up a message in the bundle.

For model `Booking` and property `checkinDate`, Web Flow tries a key of the form:

```properties
booking.checkinDate.typeMismatch=Check-in date must follow yyyy-MM-dd format.
```

Where:

- `booking` is the short name of model class `Booking`.
- `checkinDate` is the property receiving the data.
- `typeMismatch` is the type conversion error code.

If no specific key is found, Web Flow tries the general key for the error code and passes the field name as an argument:

```properties
typeMismatch=The {0} field has an invalid value type.
```

This mechanism lets you provide custom messages per property without writing manual actions for every binding error. Add detailed keys for key fields while keeping general keys so users never see raw or unfriendly messages.

Binding errors and validation errors are related yet distinct. Binding fails when request data cannot be converted into the model's type; validation fails when data binds successfully yet breaks a constraint. For example, `"abc"` failing to parse as a date is a `typeMismatch` error; a properly formatted date in the past violates rule `booking.checkinDate.notFuture`.

## 9. Displaying Messages in Views

Views should display field errors next to the corresponding field when a message has a `source`, and display global notices in an appropriate banner area when no `source` is specified. Exact rendering depends on the view technology:

- With JSF, use JSF message components to show component-level or page-level messages.
- With JSP and Spring MVC, Spring's form/tag libraries display binding errors and `spring:message` resolves codes from `MessageSource`.
- With Thymeleaf or other template engines, integrate model error rendering and message lookup according to the view layer's configuration.

Do not assume every template engine automatically renders the entire `MessageContext`. Verify how your views integrate with Spring Web Flow, especially when displaying messages added by actions rather than just form binding errors.

Clearly distinguish message severities in the UI: errors should tie to fields or a prominent alert region; warnings should explain conditions needing attention; success info should appear where it cannot be mistaken for an error. Do not rely on color alone; text and accessible labels must also be clear.

## 10. Message Code and Argument Conventions

A good naming convention makes messages easy to find and prevents collisions across flows. You can structure keys by domain, object, property, and condition:

```text
booking.checkinDate.required
booking.checkinDate.notFuture
booking.checkoutDate.afterCheckin
booking.confirmed
booking.cancelled
```

Follow these guidelines:

1. Use codes stable by meaning, not tied to translated phrasing.
2. Use the exact same code for the same meaning across all locales.
3. Pass dynamic values via arguments `{0}`, `{1}`, ... instead of string concatenation.
4. Provide helpful `defaultText` when constructing messages in Java, especially during development or if a translation is missing.
5. Keep the default bundle complete so untranslated locales still have fallback text.
6. Never use message codes to decide permissions or business state; codes serve text lookup only.
7. Never put secrets, tokens, payment info, or sensitive personal data into messages or logs.

When wording changes, only edit the corresponding bundle. When business meaning changes, update the code and related tests so the flow still maps outcomes accurately.

## 11. Testing Messages and Localization

Tests should cover both message creation and locale-specific content resolution.

**Testing validators:** construct models with valid and invalid data, invoke the validator, and verify messages are added with the right `source` and severity. Check `hasErrorMessages()` on errors and ensure valid data produces zero errors.

**Testing bundle lookups:** look up the same code under Vietnamese and English locales, verifying matching text and properly ordered argument substitution. Also test a code missing a translation in a specific locale to confirm fallback text resolves cleanly.

**Testing binding:** submit an unconvertible value for a date or numeric property, verify the framework generates an appropriate error, and confirm the specific message key takes precedence over the general key.

**Testing flows:** start the flow, send an event that fails validation, verify the user stays on the current view and messages are displayed. After correcting the input and resubmitting, verify the flow advances to the next state and stale error messages no longer linger unexpectedly.

**Testing locale across multiple requests:** select a locale, step through multiple states, and verify messages keep using that locale. If the application supports switching locale mid-flow, verify the very next request uses the new locale per application policy.

A practical test scenario checklist:

| Scenario | Outcome to Verify |
|---|---|
| Check-in date in the past | Message code `booking.checkinDate.notFuture`, source `checkinDate`, severity error |
| User enters letters in date field | Type conversion message matching `booking.checkinDate.typeMismatch` or general `typeMismatch` |
| Booking succeeds | `booking.confirmed` notice with confirmation code passed in argument |
| Locale is Vietnamese | Text comes from Vietnamese bundle when translated |
| Locale lacks custom translation | Fallback text resolves from default bundle |
| User goes back to previous step | Validation runs only per transition configuration; messages do not corrupt navigation |

## 12. Common Design Mistakes

- **Hardcoding translated text in Java:** text becomes coupled to code, making new locales painful. Use message codes and bundles.
- **Using `resourceBundle` as state storage:** bundles only perform text lookup; use `messageContext` to record runtime messages during flow execution.
- **Omitting `source` on field errors:** views cannot tell where to display the error. Set `source` to the model property name.
- **Creating only a localized bundle:** other locales or untranslated codes may lack fallback text. Always maintain the default `messages.properties`.
- **Concatenating strings with translated arguments:** sentence structure varies across languages. Use placeholders inside complete sentences.
- **Confusing binding errors with business errors:** type conversion failures and data-rule failures require distinct message codes.
- **Saving translated strings too early into flow scope:** users switching locales may still see old-language text. Prefer storing codes and arguments and resolving at render time.
- **Treating messages as a security mechanism:** messages only explain outcomes; authorization and business decisions must be enforced independently.

## 13. Guiding Principles

1. Use `messageContext` to record info, warning, and error messages produced during a flow execution.
2. Use `MessageBuilder` to specify severity, source, code, arguments, and default text.
3. Let validators add errors to `MessageContext`; leverage Spring Web Flow's model and view-state validator conventions.
4. Use `resourceBundle` to look up text by code in flow expressions or views.
5. Place default `messages.properties` and locale bundles inside the flow directory when content belongs exclusively to that flow.
6. Ensure locale selection stays consistent across requests and default bundles provide fallback content.
7. Test binding errors, validation, message sources, arguments, and locale switching.

In Spring Web Flow, `messageContext` lets flows manage execution-scoped feedback messages, while `resourceBundle` provides wording in the active language. By using stable message codes, attaching errors to accurate sources, and organizing bundles with fallbacks, applications can update display text or add locales without rewriting navigation or business logic.
