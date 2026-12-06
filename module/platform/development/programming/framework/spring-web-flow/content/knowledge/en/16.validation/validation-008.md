# Recording Errors via MessageContext

In a multi-step flow, validation does more than answer whether data is valid or not. The application must also show which field needs fixing, why it failed, and where the message should appear on screen. Spring Web Flow provides `MessageContext` so validators and flow-processing components record these messages under a unified contract.

`MessageContext` holds messages produced while processing a flow request. A message can be an error attached to a model property, a form-wide error, a warning, or an informational note. Views use recorded messages to give feedback to the user; the flow relies on validation status to decide whether to advance to the next state or keep the user on the current screen.

In the Spring Web Flow module, this mechanism connects directly to `view-state` form binding and validation. It lets a multi-step journey report errors immediately at the right step instead of forcing controllers to aggregate errors and branch manually.

## 1. Role of MessageContext

`MessageContext` is a Spring Binding API used by Spring Web Flow to manage messages within the execution context. Validators receive it through `ValidationContext`; actions or other integration components can interact with the request's message context when needed.

A message typically includes:

| Part | Meaning | Example |
|---|---|---|
| Severity | Message level | `error`, `warning`, `info` |
| Source | Field or area the message relates to | `email`, `startDate`, or no source for a global error |
| Code | Key for looking up text in a message bundle | `profile.email.invalid` |
| Arguments | Dynamic values interpolated into the message | Field name, character limit, or order code |
| Default text | Fallback text when the code cannot be resolved | `Invalid email address.` |

For example, if a user enters a malformed email, the validator can record a message with severity `error`, source `email`, and code `profile.email.invalid`. The view displays the message beside the email field. If the end date precedes the start date, the validator can attach an error to `endDate` or record a form-wide error depending on UI design.

`MessageContext` is not for storing business data such as profiles, orders, or accounts. It stores validation feedback and interaction messages. Business rules and persistence still belong to the service/domain layer.

## 2. Recording messages with MessageBuilder

The common way to add a message is building a `MessageResolver` via `MessageBuilder`, then passing it to `MessageContext.addMessage(...)`. The builder lets you specify severity, source, code, arguments, and default text.

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public class ProfileChecks {

    public void validateEmail(Profile profile, MessageContext messages) {
        if (profile.getEmail() == null
                || !profile.getEmail().contains("@")) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("email")
                    .code("profile.email.invalid")
                    .defaultText("Please enter a valid email address.")
                    .build());
        }
    }
}
```

Each builder call has a specific purpose:

- `error()` marks this as a validation error. Use `warning()` or `info()` for messages that should not fail validation.
- `source("email")` links the message to the model's `email` property. The source must match the property name used by the view for binding.
- `code(...)` supplies a key to resolve text by locale.
- `defaultText(...)` provides fallback text when no matching bundle message is found.
- `build()` creates the resolver that `MessageContext` resolves and stores.

To add an error not tied to a specific field, omit `source(...)`:

```java
messages.addMessage(new MessageBuilder()
        .error()
        .code("profile.address.incomplete")
        .defaultText("Please review your address details.")
        .build());
```

Global errors suit multi-field conditions or rules that cannot be pinned accurately to one input. Whenever a responsible field can be identified, specify `source` so the user knows where to edit.

## 3. Obtaining MessageContext from ValidationContext

When a `view-state` declares a model, Spring Web Flow can invoke a validator by naming convention. The validator method receives the model and `ValidationContext`; from this context, you obtain `MessageContext` to record errors.

Example of a profile-creation form with email and age:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.stereotype.Component;
import org.springframework.webflow.execution.ValidationContext;

@Component
public class ProfileValidator {

    public void validateEnterProfile(
            Profile profile, ValidationContext context) {

        MessageContext messages = context.getMessageContext();

        if (profile.getEmail() == null
                || !profile.getEmail().matches("^[^\\s@]+@[^\\s@]+\\.[^\\s@]+$")) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("email")
                    .code("profile.email.invalid")
                    .defaultText("Email address format is invalid.")
                    .build());
        }

        if (profile.getAge() < 18) {
            messages.addMessage(new MessageBuilder()
                    .error()
                    .source("age")
                    .code("profile.age.minimum")
                    .arg(18)
                    .defaultText("Age must be at least {0}.")
                    .build());
        }
    }
}
```

In this example, `validateEnterProfile` corresponds to the state with ID `enterProfile`. `ValidationContext.getMessageContext()` returns where messages are recorded for that validation run. Each error carries a source matching the model property so the view can display it in the right place.

The email pattern here merely illustrates a simple format check. Real applications should use validation matching product requirements and never treat regexes as proof that an address can receive mail. If emails must be unique, the validator can query a service early, while the service must still enforce uniqueness on save because two requests can check concurrently.

## 4. Per-state validators and default validation

Spring Web Flow locates a model's validator via a bean naming convention derived from the model expression. For model `profile`, the bean is typically named `profileValidator`. The validator can provide a general `validate(...)` method plus state-specific methods such as `validateEnterProfile(...)`.

- `validateEnterProfile(Profile, ValidationContext)` contains rules specific to the `enterProfile` state.
- `validate(Profile, ValidationContext)` contains default rules applied to the model across states that run validation.
- When both a state-specific method and a default method exist, Web Flow applies both per validator conventions.

Splitting validation per state helps when one model travels across multiple screens. For example, `enterContact` validates only email and phone number; `reviewProfile` can verify additional conditions before confirmation. Avoid dumping every check into one giant method so unrelated rules do not fire on the wrong screen.

Register the validator as a Spring bean via component scanning or XML bean config. The bean name, model expression, and state name must match conventions. If Web Flow fails to locate the validator, check the model expression, bean name, and the Spring application context scope used by the flow.

## 5. Combining MessageContext with view-state

A `view-state` defines the bound model and the events it can emit. When the user submits an event on a transition requiring validation, Web Flow binds request data into the model and runs validation. If error messages exist, the flow keeps the user on the view-state to fix data; only when validation succeeds does the flow execute the transition.

```xml
<view-state id="enterProfile" model="profile">
    <binder>
        <binding property="email" required="true" />
        <binding property="age" required="true" />
    </binder>
    <transition on="continue" to="reviewProfile" />
    <transition on="cancel" to="profileCancelled" validate="false" />
</view-state>

<view-state id="reviewProfile">
    <!-- Display the validated data -->
</view-state>
```

The `continue` transition uses default validation. If the validator adds errors to `MessageContext`, the user stays on `enterProfile` and the view renders the messages. The `cancel` transition sets `validate="false"` so the user can leave the screen without completing the form. Skipping validation on cancel must never skip authorization checks or business rules on other actions.

You can explicitly set `validate="true"` to make intent clear. When a transition needs to skip validation, set `validate="false"` deliberately and verify that the behavior matches the user experience.

## 6. Source and attaching errors to fields

`source` is the property name the message targets. For example, if the model has `email`, `phoneNumber`, and `address.postalCode`, choose `source` to match how binding and the view access those properties. For a single-field error, a specific source lets the UI place the message next to the input and highlight the field needing attention.

| Error type | Suggested source | Reason |
|---|---|---|
| Missing or invalid email | `email` | Error belongs solely to the email field |
| Invalid postal code format | `address.postalCode` | Error belongs to a nested property |
| End date before start date | `endDate` or global source | Can guide the user to the field to adjust |
| Condition covering the entire form | Omit source | No single field is solely responsible |

Do not use a display label like `Email address` as `source` when the actual property is `email`. `source` is the model property identifier, whereas friendly labels belong to the view/message bundle.

For a cross-field rule, choose `source` to make fixing the issue easiest for the user. For instance, if `endDate` must follow `startDate`, attach the error to `endDate` and write a message explaining the relationship between both values. If both values are missing or cannot be compared, a global message can be clearer.

## 7. Parameterized messages and localization

Messages should use stable codes instead of hardcoding prose inside validators. `MessageBuilder.arg(...)` or `args(...)` passes dynamic values so the message bundle formats complete sentences per locale.

```java
messages.addMessage(new MessageBuilder()
        .error()
        .source("password")
        .code("profile.password.minimumLength")
        .arg(12)
        .defaultText("Password must contain at least {0} characters.")
        .build());
```

In the Vietnamese bundle:

```properties
profile.password.minimumLength=Mật khẩu phải có ít nhất {0} ký tự.
profile.email.invalid=Địa chỉ email không đúng định dạng.
profile.age.minimum=Tuổi phải từ {0} trở lên.
profile.address.incomplete=Vui lòng kiểm tra lại thông tin địa chỉ.
```

The English bundle keeps the same codes while swapping the text:

```properties
profile.password.minimumLength=Password must contain at least {0} characters.
profile.email.invalid=Enter a valid email address.
profile.age.minimum=Age must be at least {0}.
profile.address.incomplete=Check the address information.
```

Do not concatenate translated sentence fragments in Java. Languages differ in word order and inflection; keeping full sentences in bundles and passing only dynamic values via arguments makes localization cleaner. Always supply sensible default text when creating messages from codes, and maintain a fallback bundle to avoid missing messages.

## 8. Reading and classifying messages

`MessageContext` exposes operations to add and retrieve messages. Common methods include:

| Method | Purpose |
|---|---|
| `addMessage(...)` | Adds a `MessageResolver` to the context |
| `getAllMessages()` | Retrieves all recorded messages |
| `getMessagesBySource(source)` | Retrieves messages tied to a given source |
| `getMessagesByCriteria(criteria)` | Filters messages by criteria |
| `hasErrorMessages()` | Checks whether the context contains errors |
| `clearMessages()` | Clears messages in the context when warranted |

For example, a component might inspect the context before running a subsequent step:

```java
if (messages.hasErrorMessages()) {
    // Keep validation results so the view displays them and prompts the user to fix them.
    return;
}
```

This illustrates reading message state; in the standard `view-state` validation flow, Spring Web Flow automatically handles staying on the view when validation fails. You do not need to write custom actions replacing the built-in mechanism merely to check form errors.

Do not call `clearMessages()` casually right after a validator adds errors, or the view loses the feedback it needs. Clear messages only when starting a fresh processing cycle or when business logic explicitly requires discarding stale messages. Retaining or clearing messages must align with the view lifecycle and how the application displays errors.

## 9. Distinguishing binding errors from validation errors

When a user submits a form, errors can arise at multiple stages:

1. **Binding/conversion:** request data cannot be converted to the model's type, such as entering `abc` in a numeric `age` field.
2. **Validation:** data converted cleanly yet violates a rule, such as `age` being `15` when at least `18` is required.
3. **Business rules:** data is syntactically valid yet the operation is no longer allowed, such as an email already registered or an expired promo code.

Binding and validation typically surface through form-processing messages. For business errors, the service returns a meaningful result or appropriate exception; an action can translate that outcome into a user message if needed. Even when a validator checks a rule early, the service must re-verify critical conditions at write time because state can change between requests.

Age-input example:

| Submitted value | Stage | Feedback |
|---|---|---|
| `abc` | Type conversion fails | Message about non-numeric value |
| `15` | Binding succeeds, validation fails | Message `profile.age.minimum` |
| `25`, but account ineligible to create profile | Business rule fails | Service returns rejection; flow displays suitable message |

Do not treat the view validator as the sole line of defense. Clients can bypass forms or invoke services from another entry point. Critical invariants must be protected in the service/domain layer and database.

## 10. Business errors occurring after validation

Some errors appear only when the service performs the operation. For instance, the validator checks that an email is not taken, yet another request registers that email moments later. The database rejects the insert due to a unique constraint. The service must turn that situation into a handleable business outcome; an action can add an appropriate message to the context or route the user to a dedicated handling state.

When creating messages from service outcomes, separate user-explainable errors from technical failures. An email already in use is an expected business error; a dropped database connection is an infrastructure failure that must be logged and routed through exception handling. Never catch every exception and show a generic "invalid input" message.

Messages must not leak sensitive details. For example, depending on security requirements, the system may avoid publicly confirming whether an email belongs to an existing account. Messages should guide the user on next steps without exposing other users' data.

## 11. Testing MessageContext

Validator tests should verify both message content and message structure—not merely that the validator returns or avoids throwing exceptions.

Cases to include:

1. Valid data adds no error messages.
2. Malformed email adds a message with source `email`, severity `error`, and the right code.
3. Under-minimum age adds a message attached to `age` with the exact threshold argument.
4. Cross-field errors attach to the intended source or global message per design.
5. When multiple errors occur together, all expected messages are recorded.
6. Messages without a specific translation still have default text or bundle fallback.
7. A transition with `validate="false"` allows leaving the view as requested without running model validation.
8. Service business errors map to appropriate feedback, while technical errors follow exception handling.

Validator-level tests can create a mock `MessageContext` or use an implementation from Spring Binding, invoke the validator method, and assert messages by source and severity. Integration tests start the flow, send events from the `view-state`, verify the user remains on screen when errors exist, and confirm the flow advances once corrected.

Test binding/conversion and validation separately as well. An input that fails conversion to the model type may prevent the validator from seeing the expected value; therefore, never rely on validator unit tests alone to conclude form binding works properly.

## 12. Common design mistakes

- **Omitting `source` on field errors:** the view cannot tell which input owns the message. Use the exact property name bound by the model.
- **Using prose as message codes:** codes that vary by language break coordination between validators and views. Use stable keys and keep prose in bundles.
- **Using warning instead of error when blocking transitions:** messages without error severity may not fail validation as expected. Use `error()` for issues that must be fixed before advancing.
- **Placing critical business rules only in validators:** other requests can bypass validation. Enforce invariants in the service/domain and database.
- **Clearing messages before rendering:** users cannot see why the form stayed on screen. Clear only when the prior message cycle genuinely ends.
- **Using a `source` that mismatches the property:** the view cannot associate the error with the field. Align `source` with the model property name.
- **Turning every exception into a validation message:** technical failures get hidden and become hard to operate. Separate business results from exceptions.
- **Writing one giant validator for all states:** unrelated rules execute on the wrong screens. Split methods by state and reserve default validation for genuinely shared rules.

## 13. Principles for applying MessageContext

1. Obtain `MessageContext` from `ValidationContext` inside `view-state` validators.
2. Build messages via `MessageBuilder` with appropriate severity, source, code, arguments, and default text.
3. Attach field errors to exact property names; use global messages for errors not tied to a single input.
4. Split validation per state so each screen checks only relevant conditions.
5. Let Spring Web Flow orchestrate transition validation; suppress with `validate="false"` only when the journey requires it.
6. Distinguish binding, validation, and business errors; guard critical rules in the service/domain layer.
7. Test messages across source, severity, code, arguments, locale, and transition behavior.

`MessageContext` turns validation into structured feedback inside a Spring Web Flow journey. When validators supply accurate sources and severities, messages use stable codes, and `view-state` coordinates staying or advancing, users know exactly what to fix and the application maintains clear boundaries among interaction, validation, and business logic.
