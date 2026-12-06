# Customizing ExpressionParser, Conversion, and Validation

## 1. Three Extension Points Solving Three Different Questions

In Spring Web Flow, a multi-step journey is organized with states, events, and transitions. For a `view-state` to accept data and advance properly, the system also needs to interpret expressions, convert HTTP strings into Java types, and validate the model.

This lesson belongs to the **Listeners and Extensions** chapter of the **SPRING_WEB_FLOW** module. The goal is to wire these extension services properly into the flow builder, use them in multi-step forms, and help users fix invalid input when errors occur.

| Mechanism | Question to Answer | Example in a Room-Booking Flow |
| --- | --- | --- |
| Expression parser | Which object does an expression reference and how is it evaluated? | `bookingAction.confirm(booking, messageContext)` |
| Conversion and formatting | What Java value does the input string represent? | `26/11/2026` to `LocalDate`, `a-101` to `RoomCode` |
| Validation | Do the parsed values satisfy the current step's rules? | The end date must be after the start date |

A non-existent date like `31/02/2026` is a conversion error. Two real dates in reversed order are a validation error. A misspelled bean name inside `evaluate` is a configuration or expression evaluation error. These three failures require different handling.

Listeners are suited to observing execution lifecycles, measuring duration, or recording events. Changing date formats or selecting validation groups belongs in their respective services; moving them into listeners makes form behavior hard to trace.

## 2. Path of a Form Submission

Consider a user at the `schedule` step clicking the `next` button:

```mermaid
flowchart TD
    A[HTTP POST: execution key, event, form data] --> B[Locate flow execution and view-state]
    B --> C[Bind permitted fields]
    C --> D[Convert strings to property types]
    D --> E[Validate model per step configuration]
    E --> F{Errors blocking transition?}
    F -->|Yes| G[Re-render view and display messages]
    F -->|No| H[Run transition action if any]
    H --> I{Action allows continuing?}
    I -->|Yes| J[Enter target state]
    I -->|No| G
```

The diagram shows the normal view-postback path. The `bind`, `validate`, and transition action settings can change that path. When binding one field fails, never assume the entire model updated atomically: some other properties may have already received new values while the failing property retains its prior value.

Expressions participate in many places, from resolving models to invoking actions. They are not merely a step that runs after validation. Expressions are parsed when the framework builds flow components and evaluated against the execution context when needed. The Spring Binding contract supports both standard and template expressions. See [ExpressionParser API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/binding/expression/ExpressionParser.html).

## 3. Choosing a Shared Configuration Point

The examples use Spring MVC, SpEL, and Bean Validation under the `jakarta.validation` namespace. When applying this to an older application using `javax.validation`, choose libraries aligned with your Spring/Web Flow version. Never mix the two namespaces in the same model and validator provider.

This covers only the flow services configuration, not the full web application. The application still needs a flow executor, handler mapping/adapter, view resolver, templates, and a compatible Bean Validation provider.

```xml
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
         http://www.springframework.org/schema/beans
         https://www.springframework.org/schema/beans/spring-beans.xsd
         http://www.springframework.org/schema/webflow-config
         https://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <bean id="applicationConversionService"
          class="example.booking.BookingConversionService"/>

    <bean id="flowConversionService"
          class="org.springframework.binding.convert.service.DefaultConversionService">
        <constructor-arg ref="applicationConversionService"/>
    </bean>

    <bean id="coreSpelParser"
          class="org.springframework.expression.spel.standard.SpelExpressionParser"/>

    <bean id="flowExpressionParser"
          class="org.springframework.webflow.expression.spel.WebFlowSpringELExpressionParser">
        <constructor-arg index="0" ref="coreSpelParser"/>
        <constructor-arg index="1" ref="flowConversionService"/>
    </bean>

    <bean id="flowValidator"
          class="org.springframework.validation.beanvalidation.LocalValidatorFactoryBean"/>

    <webflow:flow-builder-services id="flowBuilderServices"
          expression-parser="flowExpressionParser"
          conversion-service="flowConversionService"
          validator="flowValidator"/>

    <webflow:flow-registry id="flowRegistry"
          flow-builder-services="flowBuilderServices">
        <webflow:flow-location id="booking"
              path="/WEB-INF/flows/booking/booking-flow.xml"/>
    </webflow:flow-registry>
</beans>
```

Crucially, `flowRegistry` must reference the `flowBuilderServices` you just configured. Simply declaring converter or parser beans in the application context does not prove the flows use them. The builder API exposes the corresponding hooks for parser, conversion service, and validator: [FlowBuilderServicesBuilder](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/config/FlowBuilderServicesBuilder.html).

In the example, both the parser and the flow builder receive `flowConversionService`, avoiding two conversion paths with different converter sets.

## 4. Customizing ExpressionParser According to Contract

### 4.1. Distinguishing Spring's Parser from Web Flow's Parser

| Fully Qualified Name | Role |
| --- | --- |
| `org.springframework.expression.ExpressionParser` | Expression contract in Spring Framework |
| `org.springframework.binding.expression.ExpressionParser` | Spring Binding contract used by Web Flow |

`SpelExpressionParser` directly implements the first contract. Therefore, never pass it directly to the `expression-parser` attribute of `flow-builder-services`.

`WebFlowSpringELExpressionParser` wraps SpEL and adds Web Flow-specific property accessors. Its constructors accept a SpEL parser alone or along with a Spring Binding conversion service. That is why the configuration above has a two-layer parser setup. See [WebFlowSpringELExpressionParser API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/expression/spel/WebFlowSpringELExpressionParser.html).

### 4.2. Distinguishing Expressions from String Literals

In flow XML, this example is a method invocation:

```xml
<evaluate expression="bookingAction.confirm(booking, messageContext)"/>
```

You do not wrap `expression` contents in `#{...}`. Conversely, template-capable attributes can combine literal text and expressions:

```xml
<view-state id="review" view="review-#{flowScope.viewVariant}"/>
```

In the template example, `viewVariant` must be set server-side from a controlled set of values, such as `standard` or `compact`.

A common pitfall is `validation-hints`. It is an expression; to pass a literal group-name string, the string must be single-quoted inside the XML attribute:

```xml
<view-state id="schedule" model="booking"
            validation-hints="'schedule'"/>
```

Here, `'schedule'` is a String literal. If you omit the single quotes, the parser tries to look up a property or variable named `schedule`.

### 4.3. When Do You Need Deeper Extension?

Prefer calling named beans for business logic, such as `bookingPolicy.canContinue(booking)`. Only consider a custom property accessor when there is a genuinely repetitive data-access pattern that needs integration into expressions.

The SpEL adapter class provides `addPropertyAccessor(...)`; if you register an accessor, register it at startup, keep its access scope narrow, and never store request data inside a shared accessor. See [SpringELExpressionParser API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/binding/expression/spel/SpringELExpressionParser.html).

If you implement Spring Binding's `ExpressionParser` yourself, preserve the semantics of `ParserContext`, expected result types, templates, property reads/writes, and parse/evaluation errors. Rewriting the parser merely to change a date format creates unnecessary responsibility.

Never feed user-supplied input into the parser as expression code. Form data must go through binding/conversion. Swapping the parser also does not replace resource access control or business validation in services.

## 5. Conversion Service: Wiring the Right Adapter and Delegate

| Interface | Consumer |
| --- | --- |
| `org.springframework.core.convert.ConversionService` | Spring Framework, SpEL, formatting, and Spring MVC |
| `org.springframework.binding.convert.ConversionService` | Spring Binding/Web Flow conversion contract |

`org.springframework.binding.convert.service.DefaultConversionService` has a constructor accepting a Spring Core conversion service as a delegate. Thus, the configuration defines `applicationConversionService` at the Spring layer, then wraps it as `flowConversionService`. See [DefaultConversionService API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/binding/convert/service/DefaultConversionService.html).

Do not confuse this class with `org.springframework.core.convert.support.DefaultConversionService`: same short name, different package and different role.

### 5.1. Value Object for Room Code

The model holds a room code, while looking up the actual room and checking booking permission belong in a service. That keeps the converter from querying the database on every form rebind.

```java
package example.booking;

import java.io.Serializable;
import java.util.Locale;
import java.util.Objects;

public final class RoomCode implements Serializable {
    private static final long serialVersionUID = 1L;
    private final String value;

    public RoomCode(String raw) {
        String normalized = Objects.requireNonNull(raw, "roomCode")
                .trim().toUpperCase(Locale.ROOT);
        if (!normalized.matches("[A-Z]-[0-9]{3}")) {
            throw new IllegalArgumentException("Room code must have format A-101");
        }
        this.value = normalized;
    }

    public String getValue() {
        return value;
    }

    @Override
    public boolean equals(Object other) {
        return other instanceof RoomCode
                && value.equals(((RoomCode) other).value);
    }

    @Override
    public int hashCode() {
        return value.hashCode();
    }

    @Override
    public String toString() {
        return value;
    }
}
```

Input converter:

```java
package example.booking;

import org.springframework.core.convert.converter.Converter;

public final class StringToRoomCode implements Converter<String, RoomCode> {
    @Override
    public RoomCode convert(String source) {
        return source.isBlank() ? null : new RoomCode(source);
    }
}
```

Blank input returns `null` so `@NotNull` expresses the required constraint. Malformed input must trigger a conversion error; never silently coerce it to a default code. Rules for registering and using converters are documented in [Spring Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html).

### 5.2. Bidirectional Formatter for Dates

For both input and display, `Formatter<T>` provides both `parse` and `print` while receiving `Locale`. Formatters must be thread-safe when shared across requests. See [Spring Field Formatting](https://docs.spring.io/spring-framework/reference/core/validation/format.html).

This example fixes the UI contract to `dd/MM/uuuu` regardless of locale. If an application changes date patterns per locale, design both directions under the same policy.

```java
package example.booking;

import java.text.ParseException;
import java.time.LocalDate;
import java.time.format.DateTimeFormatter;
import java.time.format.DateTimeParseException;
import java.time.format.ResolverStyle;
import java.util.Locale;
import org.springframework.format.Formatter;

public final class BookingDateFormatter implements Formatter<LocalDate> {
    private static final DateTimeFormatter FORMAT = DateTimeFormatter
            .ofPattern("dd/MM/uuuu", Locale.ROOT)
            .withResolverStyle(ResolverStyle.STRICT);

    @Override
    public LocalDate parse(String text, Locale locale) throws ParseException {
        try {
            return LocalDate.parse(text.trim(), FORMAT);
        } catch (DateTimeParseException ex) {
            ParseException failure = new ParseException(
                    "Date must match dd/MM/yyyy and be valid",
                    Math.max(0, ex.getErrorIndex()));
            failure.initCause(ex);
            throw failure;
        }
    }

    @Override
    public String print(LocalDate value, Locale locale) {
        return value.format(FORMAT);
    }
}
```

`uuuu` combined with strict parsing works properly for `LocalDate` years. With this design, `29/02/2028` is valid, while `29/02/2027` is not silently adjusted to another day.

If using HTML `<input type="date">`, browsers send ISO values like `2026-11-26`; in that case use an ISO policy instead of this `dd/MM/uuuu` formatter. This lesson uses text inputs so both ends share a single format.

### 5.3. Registering the Application Conversion Set

```java
package example.booking;

import org.springframework.format.support.DefaultFormattingConversionService;

public final class BookingConversionService
        extends DefaultFormattingConversionService {

    public BookingConversionService() {
        addConverter(new StringToRoomCode());
        addConverter(RoomCode.class, String.class, RoomCode::getValue);
        addFormatter(new BookingDateFormatter());
    }
}
```

The reverse converter for `RoomCode` lets the view receive codes such as `A-101` again. Never assume having a `String -> RoomCode` converter means the reverse direction works automatically.

Registering a formatter for `LocalDate` globally affects every property of that type using that service. If individual fields need different formats, use formatting annotations or distinct value types rather than changing global rules per request.

### 5.4. Sharing with Spring MVC

If configuring MVC with XML in visibility of the same beans, you can connect MVC to the same delegate:

```xml
<!-- Inside MVC config, with the mvc namespace declared. -->
<mvc:annotation-driven conversion-service="applicationConversionService"
                       validator="flowValidator"/>
```

Do not add a second `<mvc:annotation-driven>` if the application already has one; update the existing MVC configuration. With Java configuration or Spring Boot, use your application's corresponding configuration mechanism to share converters/formatters.

`@InitBinder` in an MVC controller does not prove the flow binder received the same setup. When a controller URL parses dates properly yet a flow fails, inspect the actual conversion service on both branches first.

## 6. Model and Step-by-Step Validation Groups

The example flow has three steps: choose schedule and room, enter contact details, then confirm. Date and room are required in the first step; email is required in the contact step.

```java
package example.booking;

import java.io.Serializable;
import java.time.LocalDate;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public class BookingForm implements Serializable {
    private static final long serialVersionUID = 1L;

    public interface Schedule { }
    public interface Contact { }

    @NotNull(groups = Schedule.class, message = "Please select a room")
    private RoomCode roomCode;

    @NotNull(groups = Schedule.class, message = "Please enter start date")
    private LocalDate startDate;

    @NotNull(groups = Schedule.class, message = "Please enter end date")
    private LocalDate endDate;

    @NotBlank(groups = Contact.class, message = "Please enter contact email")
    @Email(groups = Contact.class, message = "Email format is invalid")
    private String email;

    public RoomCode getRoomCode() { return roomCode; }
    public void setRoomCode(RoomCode roomCode) { this.roomCode = roomCode; }

    public LocalDate getStartDate() { return startDate; }
    public void setStartDate(LocalDate startDate) { this.startDate = startDate; }

    public LocalDate getEndDate() { return endDate; }
    public void setEndDate(LocalDate endDate) { this.endDate = endDate; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}
```

`Schedule` and `Contact` are marker interfaces. `BeanValidationHintResolver` can resolve `schedule` and `contact` hints to the model's corresponding nested types; an unrecognized hint is a configuration error, not a user data error. See [BeanValidationHintResolver](https://raw.githubusercontent.com/spring-projects/spring-webflow/main/spring-webflow/src/main/java/org/springframework/webflow/validation/BeanValidationHintResolver.java).

When explicitly selecting the `Schedule` group, never assume constraints in the `Default` group will run automatically alongside it. If you have shared rules in `Default`, also include the `default` hint or design explicit group inheritance.

Validation groups only select which constraints run. They do not decide which fields get bound, do not check permissions, and do not automatically make the model safe to write to the database.

## 7. Convention-Based Validation and Cross-Field Errors

Property constraints do not express `endDate > startDate`. We use a dedicated validator whose bean name matches the model name, `bookingValidator`:

```java
package example.booking;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.validation.ValidationContext;

public final class BookingValidator {
    public void validateSchedule(BookingForm booking,
                                 ValidationContext context) {
        checkDateRange(booking, context);
    }

    public void validateReview(BookingForm booking,
                               ValidationContext context) {
        checkDateRange(booking, context);
    }

    private void checkDateRange(BookingForm booking,
                                ValidationContext context) {
        // Do not treat model values as fresh if a field just failed binding.
        if (context.getMessageContext().hasErrorMessages()) {
            return;
        }
        if (booking.getStartDate() == null || booking.getEndDate() == null) {
            return;
        }
        if (!booking.getEndDate().isAfter(booking.getStartDate())) {
            context.getMessageContext().addMessage(new MessageBuilder()
                    .error()
                    .source("endDate")
                    .code("booking.endDate.afterStart")
                    .defaultText("End date must be after start date")
                    .build());
        }
    }
}
```

Register the bean in the application context visible to the flow:

```xml
<bean id="bookingValidator" class="example.booking.BookingValidator"/>
```

With `model="booking"` and state `schedule`, the convention calls `validateSchedule(BookingForm, ValidationContext)`. The bean name is based on the model name; do not rename it to `bookingFormValidator` simply because the Java class is `BookingForm`. `ValidationHelper` resolves the bean by model name and calls the method by state. Bean Validation and convention-based validation can work together, so avoid duplicating the same rule in multiple places. See [ValidationHelper](https://raw.githubusercontent.com/spring-projects/spring-webflow/main/spring-webflow/src/main/java/org/springframework/webflow/validation/ValidationHelper.java).

`source("endDate")` attaches the error to that field; omitting source fits a form-wide error better. The `booking.endDate.afterStart` code can be localized via a message bundle, while `defaultText` serves as fallback text.

`ValidationContext` in this example belongs to package **`org.springframework.binding.validation`**. It provides message context, user event, and principal; do not confuse it with an application class of the same name. See [ValidationContext API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/binding/validation/ValidationContext.html).

Skipping cross-field checks when errors already exist in this example prevents cascading messages. If you want to collect multiple independent errors in a single submit, write finer-grained checks per successfully bound field.

## 8. Assembling the Multi-Step Flow

The file below illustrates the flow definition. `bookingAction` is an application bean described in the persistence handling section below.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="booking" class="example.booking.BookingForm"/>

    <view-state id="schedule" view="schedule" model="booking"
                validation-hints="'schedule'">
        <binder>
            <binding property="roomCode"/>
            <binding property="startDate"/>
            <binding property="endDate"/>
        </binder>
        <transition on="next" to="contact"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="contact" view="contact" model="booking"
                validation-hints="'contact'">
        <binder>
            <binding property="email"/>
        </binder>
        <transition on="next" to="review"/>
        <transition on="back" to="schedule" validate="false"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review" view="review" model="booking"
                validation-hints="'schedule,contact'">
        <binder>
            <binding property="roomCode"/>
            <binding property="startDate"/>
            <binding property="endDate"/>
            <binding property="email"/>
        </binder>
        <transition on="confirm" to="completed">
            <evaluate expression="bookingAction.confirm(booking, messageContext)"/>
        </transition>
        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <end-state id="completed" view="completed"/>
    <end-state id="cancelled" view="cancelled"/>
</flow>
```

`<var>` creates the per-execution object; the model stays in flow scope across steps. Making it `Serializable` supports snapshot or session storage strategies requiring serialization; nested objects must also fit the active repository strategy.

`<binder>` restricts which properties are accepted at each view. In `contact`, a request attempting to inject `roomCode` cannot validly modify the room. At `review`, the example permits rebinding business fields and validates both groups on confirm. If the product requires a read-only review step, design a dedicated confirmation path and re-validate the model server-side rather than casually disabling binding and assuming all validation still runs unchanged.

Neither `price`, `ownerId`, nor payment status appears in the binder. Services must resolve pricing and ownership from trusted server-side sources.

### 8.1. Back and Cancel Have Different Meanings

At the `contact` step, `back` disables validation while keeping binding enabled, preserving the partially typed email. `validate="false"` does not disable binding. If a field has a conversion error, the back button might still not proceed as expected. To discard current input completely, set both `bind="false"` and `validate="false"`, as on the cancel button. Per-transition validation disabling is covered in the [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/).

In subflows, explicitly define passed inputs/outputs and validation groups on receiving states. Shared service configuration does not automatically apply the parent flow's validation groups to states inside a child flow.

### 8.2. Wiring the Form to the Model and Error Messages

A JSP fragment for the `schedule` step could look like:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form modelAttribute="booking" method="post"
           action="${flowExecutionUrl}">
    <form:errors path="*" element="div"/>

    <label for="roomCode">Room code</label>
    <form:input path="roomCode" id="roomCode"/>
    <form:errors path="roomCode"/>

    <label for="startDate">Start date (dd/MM/yyyy)</label>
    <form:input path="startDate" id="startDate"/>
    <form:errors path="startDate"/>

    <label for="endDate">End date (dd/MM/yyyy)</label>
    <form:input path="endDate" id="endDate"/>
    <form:errors path="endDate"/>

    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
```

This snippet illustrates binding and events; the application needs view configuration and form security protections, including CSRF if required by Spring Security. When polishing the UI, choose either summary errors or per-field errors if rendering both duplicates the same message.

When testing the UI, enter an invalid date after previously entering a valid one. That scenario quickly exposes a bug where the view displays the old model value instead of the rejected user input needing correction.

## 9. Validation Does Not Replace Business Confirmation

Suppose the user passed every step, yet another user just booked the room. That failure depends on time-varying state and must be detected inside the write transaction; it cannot be solved solely by `@NotNull` or a room-lookup converter.

Recommended contract for `bookingAction.confirm`:

1. Receive the form that passed structural checks in the flow.
2. Call the service to re-verify user identity, authorization, room, pricing, and booking rules.
3. Check and persist inside an appropriate transaction; protect consistency under concurrent requests.
4. On success, return `true` to transition to `completed`.
5. For expected business errors such as no availability, add a message to `MessageContext` and return `false` so the user stays on `review`.

Never place order creation or room-hold side effects inside converters, formatters, or validators run during step transitions. Those components can be re-invoked when users go back, edit forms, or replay requests. Saving actions need an idempotency/deduplication strategy suited to the domain.

For unexpected errors such as database unavailability, the action/service can throw an exception so the application's error-handling mechanism decides recovery. Never catch all exceptions and relabel them as "invalid date": doing so blurs the line between user-fixable input errors and infrastructure failures.

When a flow execution expires or an execution key is no longer valid, validators cannot recover it. The application needs a restart or draft-recovery path by design. Never store requests, `Errors`, `MessageContext`, or singleton validators in flow scope to preserve errors across sessions.

## 10. Extending How Validation Hints Are Resolved When Needed

By default, use group names supported by `BeanValidationHintResolver`. If multiple flows share business aliases that differ from class names, you can implement `ValidationHintResolver` and register it via `validation-hint-resolver` on `flow-builder-services`.

For instance, a product's `draft` hint could map to `BookingForm.Schedule`, while `complete` maps to both `Schedule` and `Contact`. The resolver should only perform mapping—never read the form to run business logic or mutate booking state.

The extension contract is:

```java
Object[] resolveValidationHints(
        Object model, String flowId, String stateId, String[] hints);
```

If a hint cannot be resolved, fail loudly with a clear configuration error rather than returning an empty group array and letting unvalidated data slip through. When handling multiple model types, do not force every hint in the application onto `BookingForm`'s groups. See [ValidationHintResolver API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/validation/ValidationHintResolver.html).

## 11. Diagnosing by Symptom

| Symptom | What to Check | Resolution |
| --- | --- | --- |
| Startup bean type error on parser | Passed `SpelExpressionParser` directly to Spring Binding hook | Wrap with `WebFlowSpringELExpressionParser` |
| Converter bean exists yet flow still fails type conversion | Registry uses different builder services or adapter uses different delegate | Trace registry → builder services → conversion service → delegate |
| Controller parses dates fine yet flow fails | Two branches use different formatter sets | Wire the same service or same formatter registration mechanism |
| Hints cause property-not-found error | String literal missing single quotes | Use `validation-hints="'schedule'"` |
| Group selected yet email is not validated | State runs only `Schedule` or constraint is in wrong group | Check state/transition groups and constraint annotations |
| Custom validator does not run | Wrong bean name, state ID, or method signature | Match `booking`, `bookingValidator`, `validateSchedule` |
| Same error appears multiple times | Constraint and validator duplicate the rule, or view renders errors twice | Assign one owner per rule and one display format |
| Clicking Back stays stuck due to bad type | Validation disabled without disabling binding | Decide explicitly whether to keep or discard current step input |
| Invalid date silently turns into another date | Non-strict parser or silent fallback converter | Use strict parsing and check error messages |
| Saved twice | Repeated side effect or missing deduplication | Handle in save action/service and transaction |

When logging to troubleshoot, record flow ID, state ID, event, and error code. Avoid dumping full models, emails, tokens, or execution keys into routine diagnostic logs.

## 12. Practice Exercise and Observation Criteria

Practice on a working Web Flow application. The scenarios below are an example verification plan, not a claim that the application was executed inside this document.

| Action | Expected Observation |
| --- | --- |
| Enter `a-101` and valid dates, click Next | Code normalizes to `A-101`; advances to contact even before email is filled |
| Enter `31/02/2026` | Stays on `schedule`, shows date field error, does not invoke confirm action |
| Enter `29/02/2028` | Parses successfully; other rules evaluated independently |
| Enter two valid dates with end date equal to start date | `booking.endDate.afterStart` error attached to `endDate` |
| On contact step leave email blank, click Next | Stays on `contact`, prompts for email |
| On contact step enter invalid email, click Back | Returns to schedule per transition's disabled validation policy |
| Submit an extra property outside contact's binder | Does not modify schedule-step fields |
| Reach review and confirm with valid model | Validates both groups and runs save action |
| Room runs out right before service writes | Stays on review with business message; no bad booking created |
| Cancel while form is invalid | Ends via cancelled branch without calling save service |
| Run a subflow with its own form | Subflow's scope, model name, binder, and groups follow its own configuration |

Include unit tests for converter/formatter edge cases, validator tests across date combinations, and flow postback integration tests. Calling `BookingValidator` directly alone will not catch a registry missing builder services, a wrong bean name, or a form failing to send the right event.

After completing the exercise, try explaining three design choices: why `31/02/2026` does not belong in the business validator; why `bookingValidator` is tied to the model name instead of the class name; and why a model validated by the flow still must be re-checked by the service on confirmation. Answering these three questions helps choose the right extension point whenever adding a new step to a web journey.
