# Separate Validators and Bean Lookup Conventions in Spring Web Flow

In **Spring Web Flow** (`SPRING_WEB_FLOW`), a `view-state` typically receives form data, binds it to a model, and validates it before allowing the user to move to the next step. When validation rules are only a few lines long, you can place them directly on the model. However, when business rules grow lengthy, need reuse across multiple screens, or depend on services/repositories, extracting the validator into a dedicated bean makes code easier to test and maintain.

Spring Web Flow supports resolving validators via a **model-based bean naming convention**. For example, if a `view-state` uses model `booking`, the corresponding validator is named `bookingValidator`. Through this convention, the flow locates the validator for the model without rewriting explicit validator calls on every transition. This lesson also covers convention-based validation on the model, recording errors in `MessageContext`, and distinguishing validation from binding/conversion.

## 1. Why separate the validator from the model?

Suppose a booking flow has a `booking` model with fields for guest name, email, check-in date, and guest count. Initially, the rule might simply be "guest name must not be blank". Later, requirements expand:

- Email must be validly formatted and not already used by an active booking.
- Check-in date must be in the future and within the hotel's open booking window.
- Guest count must not exceed the room type's capacity.
- Promo code must be valid on the check-in date.
- The current user must have permission to edit the booking passed into the flow.

Putting all this logic inside the `BookingForm` JavaBean forces the model to hold data, call services, and construct messages at the same time. That makes the model harder to reuse and harder to test in isolation.

Responsibilities can be separated:

| Component | Responsibility |
| --- | --- |
| `BookingForm` | Holds user-entered data and getters/setters |
| `BookingValidator` | Validates booking data |
| `BookingPolicyService` | Evaluates business rules requiring database or external system access |
| Spring Web Flow | Invokes validation during the `view-state` lifecycle and decides whether transitions proceed |
| `MessageContext` | Holds errors/messages for the view to display |

A separate validator keeps the model lightweight, easy to reuse across flows, and simple to unit-test. Still, the validator should focus on **checking**; writing to the database, booking rooms, or processing payments belongs in business services.

## 2. Two common ways to organize validation

Spring Web Flow supports both convention-based validation on the model and a separate validator bean.

| Approach | Where logic lives | Convention |
| --- | --- | --- |
| Validation by convention on the model | Method on the model named after the state | `validate` + state ID, e.g. `validateEnterBookingDetails(ValidationContext)` |
| Separate validator bean | Spring bean implementing `org.springframework.binding.validation.Validator` | Model name + `Validator` suffix, e.g. `bookingValidator` |

Both approaches record errors in `MessageContext`. When choosing a separate validator, Web Flow looks up the bean using a convention derived from the model name. Examples:

```text
Model name:       booking
Validator bean:   bookingValidator

Model name:       registration
Validator bean:   registrationValidator

Model name:       payment
Validator bean:   paymentValidator
```

Keep this naming consistent across your application context. If you use multiple validators for one model or want to customize how validators are resolved, configure it explicitly using your Web Flow version's API.

## 3. Model and view-state as the basis for validator lookup

Suppose the flow has a model named `booking`:

```java
package com.example.booking;

public class BookingForm {
    private String guestName;
    private String email;
    private Integer guestCount;

    public BookingForm() {
    }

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

    public Integer getGuestCount() {
        return guestCount;
    }

    public void setGuestCount(Integer guestCount) {
        this.guestCount = guestCount;
    }
}
```

In the flow XML:

```xml
<var name="booking" class="com.example.booking.BookingForm" />

<view-state id="enterBookingDetails"
            view="booking/details"
            model="booking">
    <binder>
        <binding property="guestName" required="true" />
        <binding property="email" required="true" />
        <binding property="guestCount" required="true" />
    </binder>

    <transition on="continue" to="reviewBooking" />
</view-state>
```

The `model="booking"` attribute identifies the object bound in the `view-state`. This model name is also the basis for resolving the corresponding validator bean `bookingValidator`.

Distinguish these two names carefully:

- `enterBookingDetails` is the **view-state ID**; it is used in the convention for finding a validation method on the model.
- `booking` is the **model name**; it is used in the convention for finding a separate validator bean.

Therefore, renaming a state ID affects method names like `validateEnterBookingDetails`, whereas renaming the model affects bean names like `bookingValidator`. When refactoring flow XML, check both conventions.

## 4. Creating a separate validator bean

A separate validator implements `org.springframework.binding.validation.Validator`. This interface receives the model to validate and a `ValidationContext` for recording errors.

Example:

```java
package com.example.booking;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.binding.validation.ValidationContext;
import org.springframework.binding.validation.Validator;

public class BookingValidator implements Validator {

    private BookingPolicyService bookingPolicyService;

    public void setBookingPolicyService(
            BookingPolicyService bookingPolicyService) {
        this.bookingPolicyService = bookingPolicyService;
    }

    @Override
    public void validate(Object model, ValidationContext context) {
        BookingForm booking = (BookingForm) model;
        MessageContext messages = context.getMessageContext();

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

        if (booking.getGuestCount() == null
                || booking.getGuestCount() < 1) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("guestCount")
                    .defaultText("Guest count must be greater than 0.")
                    .build());
        } else if (!bookingPolicyService
                .isGuestCountAllowed(booking.getGuestCount())) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("guestCount")
                    .defaultText("Guest count exceeds room capacity.")
                    .build());
        }
    }
}
```

Key points:

- `validate(Object model, ValidationContext context)` receives the model used by the `view-state`.
- `context.getMessageContext()` returns where validation errors are recorded.
- `MessageBuilder.error()` builds an error message.
- `source("email")` links the error to the `email` field so the view renders it in the right place.
- `BookingPolicyService` is injected to check rules dependent on business logic.

Checking email with `contains("@")` only illustrates the error-creation flow. Real applications should use an appropriate email validator, normalize input, and avoid overly simplistic regexes. Checking whether an email already exists must also handle database/service race conditions when creating a booking.

## 5. Registering the bean by naming convention

In the Spring application context, declare the bean named after the model plus the `Validator` suffix:

```xml
<bean id="bookingValidator"
      class="com.example.booking.BookingValidator">
    <property name="bookingPolicyService"
              ref="bookingPolicyService" />
</bean>
```

For model `booking`, the bean named `bookingValidator` is the matching convention validator. If the model in the `view-state` changes to `registration`, the corresponding validator bean name by convention becomes `registrationValidator`.

Flow configuration:

```xml
<var name="booking" class="com.example.booking.BookingForm" />

<view-state id="enterBookingDetails"
            view="booking/details"
            model="booking">
    <binder>
        <binding property="guestName" required="true" />
        <binding property="email" required="true" />
        <binding property="guestCount" required="true" />
    </binder>

    <transition on="continue" to="reviewBooking" />
</view-state>
```

When `view-state` validation executes, Web Flow resolves the validator bean from the model name. Do not place data-writing service calls inside the binder; the validator only checks and records messages.

If the application has a custom validation resolver or custom flow builder services configuration, verify which lookup rules resolve the bean. Do not create two beans with the same name in the same context or rename a bean without updating references.

## 6. How do state validation methods and validator beans differ?

When a separate validator is unnecessary, you can put a method on the model named after the state ID:

```java
package com.example.booking;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.validation.ValidationContext;

public class BookingForm {

    private String guestName;
    private String email;

    // Getters/setters

    public void validateEnterBookingDetails(
            ValidationContext context) {

        if (guestName == null || guestName.trim().isEmpty()) {
            context.getMessageContext().addMessage(
                    new MessageBuilder()
                            .error()
                            .source("guestName")
                            .defaultText("Please enter guest name.")
                            .build());
        }
    }
}
```

When the `view-state` has ID `enterBookingDetails` and model `booking`, the convention method is `validateEnterBookingDetails(ValidationContext)`.

Comparison:

| Criterion | Method on model | Validator bean |
| --- | --- | --- |
| Naming convention | `validate` + state ID | Model name + `Validator` |
| Parameters | `ValidationContext` | `Object model` and `ValidationContext` |
| Can use services | Possible, but model must receive dependencies | Can inject dependencies via Spring |
| Reusability | Usually tied to one model/state | Easy to reuse across views/flows |
| Separation of concerns | Model handles validation too | Validation lives in a separate bean |
| Best fit | Simple rules specific to one state | Complex or reusable business rules |

Do not implement both approaches to check the exact same rule unintentionally. If both the model convention method and a validator bean run, users may receive duplicate messages or have the same rule evaluated twice.

## 7. When is the validator invoked?

Validation typically runs when the user submits an event from a `view-state` that binds a model and has a transition requiring validation. General sequence:

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Spring Web Flow
    participant M as BookingForm
    participant V as bookingValidator
    participant T as Transition

    B->>W: POST form + event continue
    W->>M: Bind request values
    W->>W: Conversion and binding checks
    W->>V: Validate model per view-state
    V->>V: Check data/business rules
    V-->>W: MessageContext with or without errors
    alt Has errors
        W-->>B: Re-render view with messages
    else No errors
        W->>T: Process event continue
        T-->>B: Render reviewBooking
    end
```

If binding/conversion already failed, the model may not be in a state where the validator can evaluate all checks. Therefore, inspect errors in order: request fields → binding → conversion → validation → transition.

Transitions can adjust binding/validation behavior:

```xml
<view-state id="enterBookingDetails"
            view="booking/details"
            model="booking">
    <transition on="continue" to="reviewBooking" />

    <transition on="cancel"
                to="bookingCancelled"
                bind="false" />
</view-state>
```

`bind="false"` skips binding and validation tied to model binding for the Cancel event. This is helpful when the form is blank yet the user still needs to exit.

If you want to keep binding data while skipping validation for a specific transition, use `validate="false"` per the syntax supported by your Web Flow version. Use it only when that event does not trigger business actions requiring validated data.

## 8. Invoking the validator explicitly when ordering matters

Convention-based validator lookup suits validation tied to a model/`view-state`. Sometimes an application needs to call a validator at **a specific point**, or validate a subset of data before invoking another action. In such cases, you can reference the bean explicitly in a flow expression or via an action wrapper.

When calling a validator directly, pass the exact `ValidationContext` type required by its contract. A flow's `RequestContext` is not a `ValidationContext` and cannot substitute for it directly. For most flows, let Web Flow invoke validators by convention; create a custom wrapper/action only when you genuinely need a separately ordered validation step using the exact context API of your deployed version.

**Do not call the validator explicitly while also letting convention invoke the same validator for the same event** unless you want double validation. Pick one invocation path per validation point and test the ordering.

## 9. Field errors and global errors

A validator can add errors attached to a specific field or errors not attached to any single field.

Field error:

```java
messages.addMessage(new MessageBuilder()
        .error()
        .source("email")
        .defaultText("Email is already in use.")
        .build());
```

Global error:

```java
messages.addMessage(new MessageBuilder()
        .error()
        .defaultText("Unable to complete booking with the current information.")
        .build());
```

Field errors let the view render messages next to inputs. Global errors fit when multiple fields combine to create a single violation, such as check-out date preceding check-in date.

With JSP/Spring form tags, the view can render them as:

```jsp
<form:form modelAttribute="booking"
           method="post"
           action="${flowExecutionUrl}">
    <form:input path="guestName" />
    <form:errors path="guestName" cssClass="error" />

    <form:input path="email" />
    <form:errors path="email" cssClass="error" />

    <form:errors cssClass="global-error" />

    <button type="submit" name="_eventId_continue" value="1">
        Continue
    </button>
</form:form>
```

With JSF or Thymeleaf, message rendering syntax differs, yet preserving `source`/error codes remains essential for placing messages in the right spot.

## 10. Which validation frameworks does a validator integrate with?

Spring Web Flow can use Spring Binding's validation infrastructure and integrate with Bean Validation depending on configuration. Distinguish among them:

| Mechanism | Role |
| --- | --- |
| `org.springframework.binding.validation.Validator` | Validator under Spring Binding's contract, receiving model and `ValidationContext` |
| Method `validate${stateId}` | Validation by convention on the model |
| Bean Validation (`@NotNull`, `@Size`, `@Email`, ...) | Declarative constraints on properties/classes |
| Spring `org.springframework.validation.Validator` | Standard Spring Framework validator contract, receiving object and `Errors` |
| Business service | Checks conditions needing repository access, permissions, or external systems |

Do not confuse `org.springframework.binding.validation.Validator` with `org.springframework.validation.Validator`. The two interfaces live in different packages and have different method signatures. To use a Spring Framework validator, use an adapter/wrapper or integration configuration supported by your Web Flow version.

Bean Validation annotations also do not guarantee rules execute on their own. You need a provider, validator factory, and suitable flow builder services/configuration. Test that annotations are actually triggered when submitting the `view-state`.

## 11. Distinguishing binding, conversion, and validator bean errors

| Symptom | Responsible layer | How to handle |
| --- | --- | --- |
| Field missing from request or wrong name | Binding | Check path/name, model, and binder |
| String fails to convert to Java type | Conversion | Configure converter/formatter and show conversion error |
| Required field is blank | Required binding | Declare `required="true"` on binding |
| Invalid email format | Validator | Add constraint or format check logic |
| Guest count exceeds room capacity | Business validator/service | Check server-side policy |
| Booking does not belong to user | Authorization/service | Enforce permissions; never treat solely as a form error |
| Room just booked by another user | Concurrent business rule | Recheck at confirmation and handle conflict |

A validator cannot fix a field that failed to bind properly or failed conversion. Conversely, successful binding does not mean data is valid. Diagnosing layer by layer prevents adding validator code to work around input-mapping mistakes.

## 12. Bean lifecycle and safety across concurrent flows

Spring beans are singletons by default. A singleton `bookingValidator` can be invoked concurrently by multiple users. Therefore:

- Never store the current model, user ID, or validation errors in instance fields.
- Use local variables inside `validate`.
- Injected service dependencies must themselves be thread-safe by design.
- Do not retain `ValidationContext` or `MessageContext` after the method returns.
- If a validator caches data, enforce thread safety and never leak data across flow executions.

Unsafe example:

```java
public class UnsafeBookingValidator implements Validator {
    private BookingForm currentBooking;

    @Override
    public void validate(Object model, ValidationContext context) {
        currentBooking = (BookingForm) model;
        // Two concurrent requests can overwrite currentBooking.
    }
}
```

Safer example:

```java
public class BookingValidator implements Validator {

    @Override
    public void validate(Object model, ValidationContext context) {
        BookingForm booking = (BookingForm) model;
        // Use only local variables within the current invocation.
    }
}
```

Model and context objects belong to a specific request/flow execution; never store them on a singleton validator or share them across threads.

## 13. Testing separate validators and bean lookup conventions

Test at two levels:

**Validator unit tests:** invoke `validate(model, context)` directly with valid and invalid models; verify field/global errors are added properly. This level tests validator logic without running a flow.

**Web Flow integration tests:** launch a flow with a `view-state` using model `booking`, register `bookingValidator` in the Spring context, submit an event, and verify the validator runs. Also test misnamed or missing beans when convention lookup is relied upon.

Test matrix:

| Scenario | What to verify |
| --- | --- |
| Model `booking`, bean `bookingValidator` exists | Validator resolves and executes per config/convention |
| Bean renamed to `reservationValidator` | No longer matches model `booking`; test catches misconfiguration |
| Model renamed from `booking` to `reservation` | Validator naming convention must be updated in sync |
| State renamed | Convention method `validate${stateId}` must be reviewed |
| Invalid email | Field error attached to `email` |
| Guest count exceeds capacity | Validator/service adds appropriate business error |
| Valid data | Transitions to `reviewBooking` |
| Cancel event | Skips validation if transition uses `bind="false"` |
| Two concurrent requests | No data/context leaks between validator calls |
| Repository failure | Handled per policy; never turns infrastructure failure into validation success |

In integration tests, do not merely assert a validator mock was called. Assert the **final state**, message context, and bound model, because the goal is proving Web Flow actually blocks transitions on errors.

## 14. Common mistakes when separating validators

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| Validator is never called | Bean name does not match model convention or validation config does not use it | Check model name, bean name, and resolver config |
| `NoSuchBeanDefinitionException` | Bean not registered or outside the application context used by the flow | Check component scan/XML context |
| Validator runs twice | Both explicit evaluate and convention validation enabled | Pick one invocation path and verify ordering |
| Error does not appear next to field | Message lacks proper `source` or view omits error rendering | Set source property and add error component |
| Validator receives wrong model type | `view-state` model differs from what validator expects | Check `model` and cast safely |
| Errors reported yet state still transitions | Transition/action ran earlier or validation disabled | Check events, `bind`/`validate` flags, and action order |
| Singleton validator retains request data | Storing context/model in instance fields | Use local variables only; hold no request state |
| Repository error reported as invalid user input | Catching all exceptions and adding validation messages | Separate business errors from infrastructure failures with proper exception handling |

When debugging, enable Web Flow and Spring Binding logging at an appropriate level:

```properties
logging.level.org.springframework.webflow=DEBUG
logging.level.org.springframework.binding=DEBUG
```

Exact logger names may vary by version. Track flow ID, state ID, model name, selected validator bean, event, and message errors. Do not log full personal data.

## 15. Practice exercise: renaming the model breaks validator lookup

A flow has the configuration:

```xml
<var name="booking" class="com.example.booking.BookingForm" />

<view-state id="enterBookingDetails"
            model="booking"
            view="booking/details">
    <transition on="continue" to="reviewBooking" />
</view-state>
```

The Spring context registers:

```xml
<bean id="bookingValidator"
      class="com.example.booking.BookingValidator" />
```

After a refactoring, a developer renames the model in the flow to `reservation` but forgets to rename the bean. Validation no longer runs via convention as expected.

**Questions:**

1. Which model name drives the validator naming convention?
2. For model `reservation`, what is the matching bean name?
3. Which validation method convention is affected by state ID `enterBookingDetails`?
4. Why should the current model not be stored in an instance field of a singleton validator?
5. What integration test should be written to catch a renaming mistake?

**Solution hints:**

- Model `booking` corresponds to bean `bookingValidator`.
- When renaming the model to `reservation`, the convention bean name becomes `reservationValidator`.
- If using convention validation on the model, the state ID yields method name `validateEnterBookingDetails(ValidationContext)`.
- Singleton validators are invoked concurrently; an instance field holding model/context can be overwritten by another request.
- Tests should launch the flow with the new model name, register the properly named bean, submit invalid data, and assert the `view-state` stays on the input screen with error messages. Add a test case with a misnamed bean to verify wiring/convention.

**Key takeaway:** Extracting a validator into a Spring bean keeps models clean and centralizes validation rules. For model `booking`, the `bookingValidator` bean naming convention lets Web Flow locate the matching validator; `validate${stateId}` is a separate convention tied to the `view-state` ID. Keeping these two conventions clear, recording errors via `MessageContext`, and testing at both validator and flow-execution levels makes multi-step validation easier to maintain and more reliable.

## References

- [Spring Web Flow 2.5.x Reference Guide — Validation](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/views.html)
- [Spring Web Flow API — ValidationContext](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/binding/validation/ValidationContext.html)
- [Spring Binding API — Validator](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/binding/validation/Validator.html)
- [Spring Binding API — MessageBuilder](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/binding/message/MessageBuilder.html)

Verify against the exact Web Flow version in use, especially when your application has custom validators, Bean Validation, or custom flow builder services.
