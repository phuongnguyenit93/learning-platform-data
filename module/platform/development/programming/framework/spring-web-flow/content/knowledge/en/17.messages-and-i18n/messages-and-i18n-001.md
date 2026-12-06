# Field Messages and Global Messages in Spring Web Flow

In a multi-step web journey, messages must help users understand **where the problem occurred** and **what they need to do next**. When entering an email, an "Invalid email address" error should appear right next to the email input. When the system fails to save a registration because a service is temporarily unavailable, a message at the top of the screen is more appropriate. These two types of feedback differ in display location, data binding, and lifecycle.

This lesson belongs to the **Messages and Internationalization** chapter of `SPRING_WEB_FLOW`. Spring Web Flow models flows using **states, events, transitions, and subflows**, while coordinating **form binding, validation, scopes/sessions, and Spring MVC**. We will design messages so that users can fix data without losing progress, clearly distinguish between a field-level error and a step-level error, and see text in the interface language.

## 1. Distinguishing the Two Types of Messages

| Criterion | Field message | Global/page message |
|---|---|---|
| Attached to | A specific field such as `email` or `address.city` | An operation, a view-state, or the entire step |
| Usually appears | Near the corresponding label/input | Top of the form, bottom of the form, or a shared status area |
| Example | "Please enter a valid email" | "Unable to submit registration. Please try again later" |
| Identifier in SWF | Has `source` pointing to the field path | Does not specify a field `source` |
| How the user responds | Fix the indicated field | Read the guidance, retry, go back, or contact support |
| Typical scenarios | Binding, type conversion, step-level validation | Business errors involving multiple fields, save results, general warnings |

Besides **location**, messages also have **severity levels**:

- `ERROR`: invalid data or an action that cannot proceed.
- `WARNING`: a condition to note that does not necessarily block transitioning to the next step.
- `INFO`: confirmation of an operation or general guidance.

Severity and location are **two independent dimensions**. For example, the warning "Postal code could not be verified" can be attached to a field; whereas the error "Scheduling service is busy" is a global message. Do not assume "error = field-level" or "info = global".

## 2. Example Flow: Three-Step Registration

Suppose there are three screens:

```mermaid
flowchart LR
  A["contact\nFull name + email"] -->|next| B["address\nAddress"]
  B -->|next| C["review\nConfirmation"]
  B -->|back| A
  C -->|back| B
  C -->|confirm| D["persist\nSave data"]
  D -->|success| E["completed"]
  D -->|failure| C
```

At the `contact` step, a malformed email is a field message. At `review`, the save operation may fail because an external service is temporarily unavailable; this message belongs at the global level because no single input field caused the error.

A simple JavaBean serves as the shared model across steps:

```java
package com.example.registration;

import java.io.Serializable;

public class RegistrationDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String fullName;
    private String email;
    private String city;

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) { this.fullName = fullName; }

    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }

    public String getCity() { return city; }
    public void setCity(String city) { this.city = city; }
}
```

The model can be declared with `<var>` at the flow level and kept in `flowScope` throughout a single execution. Re-rendering a view-state due to validation errors **does not require creating a new model**.

## 3. MessageContext: Where Flow Messages Are Managed

In Spring Web Flow 2.x, `org.springframework.binding.message.MessageContext` is the interface used to collect messages produced while the flow handles binding, validation, or actions. Each message can describe:

1. **Severity**: level (`info`, `warning`, `error`, ...).
2. **Source**: related source; for field errors, this is typically the property name such as `email`.
3. **Message code**: key used to look up translated text, such as `registration.email.invalid`.
4. **Default text**: fallback sentence when no matching translation is found.
5. **Arguments** (if any): parameters to interpolate into the message template, such as maximum length.

Use `MessageBuilder` to construct messages:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public class RegistrationMessages {

    public void addInvalidEmail(MessageContext messages) {
        messages.addMessage(
            new MessageBuilder()
                .error()
                .source("email")
                .code("registration.email.invalid")
                .defaultText("Invalid email address")
                .build()
        );
    }

    public void addUnavailableService(MessageContext messages) {
        messages.addMessage(
            new MessageBuilder()
                .error()
                .code("registration.submit.unavailable")
                .defaultText("The system is busy. Please try again later.")
                .build()
        );
    }
}
```

The intentional difference lies in **`.source("email")`**. The first object is an error for the `email` field; the second object is a general error, **not attached to any field**.

A general message does not always have to be an error. The following example can be used to report success or guide the user:

```java
messages.addMessage(
    new MessageBuilder()
        .info()
        .code("registration.draft.saved")
        .defaultText("Current information saved.")
        .build()
);
```

`MessageContext` manages messages for flow activity; it is **not** a permanent message database. Persistence across state transitions and rendering also depends on how the framework creates/maintains the message context and how the view reads messages. If an application needs messages to outlive a transition or appear after the flow ends, design an appropriate storage/forwarding mechanism rather than assuming every message stays visible forever.

### How Does MessageContext Differ from BindingResult?

These two concepts are easily conflated:

- Spring Web Flow provides `MessageContext` and `MessageBuilder` to represent messages during flow execution.
- Spring MVC form tags typically work with Spring's form binding mechanism and `BindingResult` errors; mapping SWF messages to information that view rendering can read **depends on the view integration configuration**.

An error present in `MessageContext` **does not guarantee** that every HTML template, every form tag, or every UI library will automatically display it. You must check your project's view renderer and Spring MVC integration.

## 4. Attaching Messages to the Right Field

With the `RegistrationDraft` model having the `email` property, we use `source("email")`. When a form has a nested structure such as `draft.contact.email`, the property path bound to the model may be `contact.email`; keep the binder, validator, error source, and form path consistent.

### Validation Example at the `contact` View-State

SWF supports validation mechanisms that can work with `ValidationContext`, including state-name validation conventions when the model/validator is configured appropriately. For example, the following method can be placed **inside `RegistrationDraft`** to illustrate pushing a field error into the message context:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.validation.ValidationContext;

// Method inside the RegistrationDraft class.
public void validateContact(ValidationContext context) {
    String emailValue = getEmail();

    if (emailValue == null || emailValue.trim().isEmpty()) {
        context.getMessageContext().addMessage(
            new MessageBuilder()
                .error()
                .source("email")
                .code("registration.email.required")
                .defaultText("Please enter your email address.")
                .build()
        );
    } else if (!emailValue.contains("@")) {
        context.getMessageContext().addMessage(
            new MessageBuilder()
                .error()
                .source("email")
                .code("registration.email.invalid")
                .defaultText("Email address format is invalid.")
                .build()
        );
    }
}
```

Checking `contains("@")` is only an **illustrative condition**, not a production email validation algorithm. In practice, use Bean Validation `@Email` or a reliable email validator with clear test coverage. A convention like `validateContact(ValidationContext)` must be recognized by the framework according to the active validation conventions/configuration; do not assume SWF automatically calls any arbitrarily defined method.

What matters is understanding the error's path:

```mermaid
flowchart LR
  A["POST next"] --> B["Binder populates email"]
  B --> C{"Validation"}
  C -->|Invalid| D["MessageBuilder.source('email')"]
  D --> E["MessageContext"]
  E --> F["Re-render contact"]
  F --> G["Message next to email field"]
  C -->|Valid| H["Transition to address"]
```

To display the error in the right place, the view needs to know the field name. With JSP/Spring MVC form tags, a form typically looks like this (the action URL and error propagation depend on the application's SWF/Spring MVC configuration):

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="draft">

    <label for="email">Email</label>
    <form:input id="email" path="email"
                aria-describedby="email-error"/>
    <form:errors path="email"
                 id="email-error"
                 cssClass="field-error"/>

    <button type="submit" name="_eventId_next">Continue</button>
</form:form>
```

In this example, `path="email"` must match the model's field path; `source("email")` must also use the same convention. When the integration forwards validation errors to the mechanism used by `<form:errors>`, the error will be rendered next to the input. With other renderers (such as Thymeleaf), the HTML syntax and error lookup expression change, but the field identification rule stays the same.

**Important note:** `source` must not be the translated message sentence. `source` is the field location, whereas `code` is the key for looking up localized text. Avoid using `source("Invalid email address")`, because the view cannot locate the right field using that sentence.

## 5. Global Messages: When an Error Does Not Belong to a Field

Consider these scenarios:

- The registration save service is temporarily down.
- The user does not have permission to complete the operation.
- A rule involving **multiple fields** fails, such as start date must be before end date.
- The draft was modified in another tab.
- The confirmation step completes and the system needs to report the outcome.

In these cases, arbitrarily attaching the error to `email` or `city` is misleading. Add a message **without a field `source`**:

```java
context.getMessageContext().addMessage(
    new MessageBuilder()
        .error()
        .code("registration.submit.failed")
        .defaultText("Unable to complete registration. Please try again.")
        .build()
);
```

Global messages can be produced upon business processing events, such as a save failure in an `action-state`. Recommended sequence:

1. The flow receives the `confirm` event at `review`.
2. The `action-state` invokes the persistence service; the service re-checks permissions and business rules.
3. If a handleable error occurs, an action/controller adapter produces a **user-safe error code**, then adds a global message to the message context or passes the error code to the view model.
4. The flow returns to `review` (or transitions to an appropriate error state).
5. The UI renders a global banner and provides a "Retry" or "Back to edit" action.

Never expose stack traces, SQL, tokens, sensitive identifiers, or private data in user-facing messages. Technical logs use a separate mechanism for diagnostics; UI messages only need to describe the issue and how to proceed.

### Global Display Area

Simple HTML example:

```html
<div class="page-message page-message--error"
     role="alert" aria-live="assertive">
  Unable to complete registration. Please try again.
</div>
```

If the view template has a `globalMessages` list prepared by an adapter from messages **not attached to a field**, it can be rendered with JSP/JSTL:

```jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<c:forEach items="${globalMessages}" var="message">
    <div class="page-message" role="alert">
        <c:out value="${message.text}"/>
    </div>
</c:forEach>
```

Here `globalMessages` is an **application-supplied view model variable**, not a default variable guaranteed to be created by SWF in every project. The adapter needs to retrieve messages from `MessageContext`, classify them by `source`, and place the i18n-resolved content into the model. The `message.text` field in the example is a property of a display DTO, not a guarantee of the API on every SWF message object.

If you use `<form:errors path="*">`, remember this option can display **both field errors and form-wide errors** depending on the active binding mechanism. If you already render errors next to each input and also print all errors at the top of the page, users may see the same message twice. To display only global messages, filter specifically for **object/global errors** or messages without a corresponding field `source`.

### Global Messages Can Lead to Other Actions

A "Session has expired" banner should include a link to restart the flow. A "Draft saved" banner may only need to appear briefly. A "Unable to save" banner should preserve the existing data and allow retrying when safe. Design the **next action** alongside the message code.

## 6. Combining Messages with States and Transitions

Input errors and business processing errors happen at different times:

| Timing | Common error type | Appropriate handling |
|---|---|---|
| Binding before `next` transition | Cannot convert `age="abc"` to a number | Error at `age` field, stay on view |
| Validation of `contact` | Email missing or malformed | Error at `email`, stay on `contact` |
| Cross-field validation | Start time is after end time | Global message with guidance, or intentionally attached to a field to fix |
| Persistence action | Service unavailable or business rule changed | Global message, go to a recoverable error branch |
| Successful flow completion | Registration created successfully | Result page or success message after navigation |

A minimal XML flow to visualize the boundary:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft" class="com.example.registration.RegistrationDraft"/>

    <view-state id="contact" view="registration/contact" model="draft">
        <binder>
            <binding property="fullName" required="true"/>
            <binding property="email" required="true"/>
        </binder>

        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review" view="registration/review" model="draft">
        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="confirm" to="persist"
                    bind="false" validate="false"/>
    </view-state>

    <action-state id="persist">
        <!-- Action returns a success or failure event after processing. -->
        <evaluate expression="registrationAction.submit(draft)"/>
        <transition on="success" to="completed"/>
        <transition on="failure" to="review"/>
    </action-state>

    <end-state id="completed" view="registration/completed"/>
    <end-state id="cancelled" view="registration/cancelled"/>
</flow>
```

The example above describes the **action contract**: `registrationAction.submit(draft)` must return a result that SWF maps to a `success` or `failure` event. Specifically, this can use an action implementing the SWF API or a method compatible with the expression/action mechanism. **Do not assume** every exception is automatically turned into a `failure` event by the framework: exceptions must have explicit handling branches or exception handlers.

If the action returns `failure`, it needs to supply a message according to the chosen display strategy. When returning to `review`, do not clear `draft` or redirect to a brand-new flow execution just to show a message. That preserves the fields the user has already entered.

### Avoiding Displaying Errors on the Wrong Step

If the user navigates from `address` back to `contact`, an error on `address.city` must not appear as an error on `email`. The UI can classify errors by property path and state. When reprocessing an event, the application must also manage removing or replacing messages that are no longer valid after data is corrected, preventing stale messages from lingering in the wrong context.

## 7. Message Codes and Internationalization (i18n)

If Vietnamese sentences are hardcoded in Java/XML, switching languages becomes difficult and error-prone. Instead, each message has a **stable code**, and language resource bundles provide the corresponding text.

Example:

```properties
# messages_vi.properties
registration.email.required=Vui lòng nhập địa chỉ email.
registration.email.invalid=Địa chỉ email chưa đúng định dạng.
registration.submit.unavailable=Hệ thống đang bận. Hãy thử lại sau.
registration.completed=Đăng ký của bạn đã được ghi nhận.
```

```properties
# messages_en.properties
registration.email.required=Please enter your email address.
registration.email.invalid=Please enter a valid email address.
registration.submit.unavailable=The service is temporarily unavailable. Please try again.
registration.completed=Your registration has been submitted.
```

Java only references the code:

```java
messages.addMessage(
    new MessageBuilder()
        .error()
        .source("email")
        .code("registration.email.invalid")
        .defaultText("Email address format is invalid.")
        .build()
);
```

`source("email")` **does not change** when switching from Vietnamese to English. `code("registration.email.invalid")` also stays the same; only the translation and content formatting change according to `Locale`.

### MessageSource Integration

In the Spring ecosystem, `MessageSource` resolves message codes by `Locale`. Spring Java configuration example:

```java
import org.springframework.context.MessageSource;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.support.ReloadableResourceBundleMessageSource;

@Configuration
public class MessageConfiguration {

    @Bean
    public MessageSource messageSource() {
        ReloadableResourceBundleMessageSource source =
                new ReloadableResourceBundleMessageSource();
        source.setBasename("classpath:messages");
        source.setDefaultEncoding("UTF-8");
        return source;
    }
}
```

`classpath:messages` corresponds to `messages.properties`, `messages_vi.properties`, and `messages_en.properties`. Check **how Spring MVC/SWF is configured to use the message source**, locale resolver, and view renderer in your exact project version. Simply having a `MessageSource` bean does not guarantee every adapter or custom renderer automatically invokes it or picks the right locale.

With Spring MVC, `LocaleResolver` or the active locale determination mechanism decides the current language; users can choose a language according to application policy. With SWF, ensure the locale remains consistent across requests of the same execution and that messages are resolved using the appropriate locale at render time.

### Parameterized Translations

If validation requires a name of at most 80 characters, manual string concatenation is unnecessary:

```properties
# messages_vi.properties
registration.fullName.tooLong=Họ tên không được vượt quá {0} ký tự.
```

The message-creating component can pass arguments to the message resolver, depending on the `MessageBuilder` API and resolver configuration of the SWF version in use. What matters is **fixed codes, properly formatted and escaped arguments, and translations controlling sentence structure**.

Avoid putting user-entered content into message codes. Also avoid injecting untrusted HTML directly into translations. During rendering, prefer escaping content to prevent XSS; only use HTML in messages when there is an explicit sanitization and control mechanism.

## 8. UX and Accessibility for Both Message Groups

A message in the right place that is hard to see, hard to read with assistive tools, or lost on re-render still delivers a poor experience.

**For field errors:**

- Display right beside the faulty field, alongside the label and specific fix instructions.
- Preserve valid entered values; do not reset the entire form.
- When an error is present, link the input to the error region via `aria-describedby` and set `aria-invalid="true"` on the invalid field (as supported by the template/framework).
- Do not rely solely on red color to signal errors; provide clear wording.
- If there are multiple errors, you may add a summary at the top of the form with links to the fields, while avoiding noisy duplicate messages.

**For global messages:**

- Place them in an immediately discoverable area with context and a next action.
- Use `role="alert"` for urgent errors and `role="status"` for less urgent information; avoid turning every message into an alert that constantly interrupts screen readers.
- If an error blocks continuation, keep the screen and data so the user can retry or go back.
- If the flow ends, the result page must still be able to display messages even after the execution scope has ended.
- Do not include sensitive internal details in error sentences.

### Placing Messages in the Context of the Current Step

A sentence like "An error occurred" is too vague. At the address step, "Unable to verify postal code, you can edit and try again" is more helpful. At the review step, "Unable to submit registration; the information you entered is still preserved in the current session" helps users understand the actual state, **if** the flow/application truly retains the data under that design.

Do not promise "Your data is always saved" when there is no durable draft persistence mechanism.

## 9. Testing Field Messages and Global Messages

Flow tests must verify both **state** and **messages**. A test that only verifies `contact` does not transition to `address` does not yet prove that the user is clearly shown which field is wrong.

| Scenario | Flow expectation | Message expectation |
|---|---|---|
| Email empty, click `next` | Stay on `contact` | Error with source `email`, code `registration.email.required` |
| Email malformed | Stay on `contact` | Error with source `email`, not turned into an unclear business banner |
| Valid email | Transition to next step | Old email error is gone |
| Save fails due to service | Return to `review` or error state | Global error message, not mistakenly attached to `email` |
| User clicks `back` | Return to previous step | Not blocked by validation errors of the incomplete step |
| Switch locale `vi` → `en` | State and data unchanged | Same message code, text translated to the selected language |
| Two input errors | Stay on screen | Each error attached to the right property path; summary does not confuse with duplicates |

A validator API-level test can inspect `MessageContext`:

```java
// Pseudocode describing assertions; use the project's mock/stub for ValidationContext.
draft.setEmail("invalid");
draft.validateContact(validationContext);

MessageContext messages = validationContext.getMessageContext();

// Verify there is an error for the "email" field with the expected message code.
// Do not only check messages.hasErrorMessages() while ignoring source.
```

For integration tests, open the flow through the exact Spring MVC URL, send a request with event `_eventId_next`, verify the rendering of `form:errors` or the corresponding view adapter, then switch locales and verify the text. Include tests for refresh, conversion errors, navigating back to a previous step, and timeouts to catch lost messages or leaks across executions.

## 10. Common Implementation Mistakes and Fixes

### 10.1. Using One Generic Message for All Input Errors

An error like "Form is invalid" tells the user something failed, but not where to fix it. Add messages with a `source` matching the invalid field, and only use a summary message when it genuinely helps orient the user.

### 10.2. Attaching the Wrong Field Path

If the model stores `contact.email` but the validator sends `source("email")`, the view may fail to find the error when rendering `path="contact.email"`. Use a single path convention across model, binder, validator, and view; test models with nested properties as well.

### 10.3. Assuming `MessageBuilder` Renders HTML Automatically

`MessageBuilder` creates a message descriptor. The view is responsible for reading messages, looking up translations, and rendering them in the right position. Integration testing is the way to verify the actual behavior of each form/view library.

### 10.4. Creating Messages Unconditionally in `<on-render>`

`<on-render>` can re-execute when the user refreshes or when validation re-renders the view. If each execution adds the same error regardless of current state, the list may accumulate duplicates or show stale messages. Create errors when validation/actions run, and manage message lifecycles appropriately.

### 10.5. Letting Business Errors Bubble Up as Unhandled Exceptions

An exception in an action-state **does not automatically** turn into a `failure` event and a user-friendly banner. Define a clear business result contract or appropriate exception handler, while logging details to a separate observability system.

### 10.6. Skipping Locale and Fallback Testing

A missing translation can cause users to see a message code or a default sentence in the wrong language, depending on the resolver. Standardize fallbacks, verify keys across all supported languages, and test common errors with real locales.

### 10.7. Validating Only at the View Layer and Forgetting Service Verification

Validation messages help users correct their input. They do not replace server-side validation on save, authorization checks, up-to-date data state checks, and idempotent/duplicate-request handling. When the service detects a final error, it must return a safe business code and express it with an appropriate message.

## 11. Practice Exercise

Extend a three-step **consultation booking** flow: `contact`, `schedule`, `review`.

**Requirements:**

1. Create `BookingDraft` with `email`, `phone`, `startTime`, and `serviceType`.
2. At `contact`, a missing or invalid email must appear **next to the email field**, with its own message code and without losing entered data.
3. At `schedule`, if `startTime` is in the past, attach the error to `startTime`. If the service is no longer accepting bookings, display a **global message**.
4. When `review` submits a save request but the service is busy, let the user retry; do not include internal technical details in the banner.
5. Prepare Vietnamese and English files for at least four message codes and test switching locales.
6. Test `next`, `back`, and `confirm` events; verify field errors have the correct `source` and global messages have no field `source`.
7. Produce HTML where assistive tools can read errors; global messages do not duplicate endlessly upon re-render.

**Review questions:**

- When the email is invalid, should you use `.source("email")` or leave source empty? **Use the field's source** so the view points out the exact location to fix.
- When the service cannot save, should you attach the error to `email`? **No**, because the problem does not belong to the email field; use a global message and an appropriate handling branch.
- Does `MessageContext` guarantee that JSP automatically renders all messages? **No**, you need view integration to read and render them properly.
- When switching the interface from Vietnamese to English, what should stay the same? **Message code and field source**; only the locale-resolved text changes.
- Should validation errors on step 2 block the user from clicking `back`? Usually **no**; you can configure the `back` transition with `bind="false" validate="false"`.

## 12. Pre-Release Flow Checklist

- [ ] Every field error has the exact `source` property path.
- [ ] Global messages are not arbitrarily attached to an unrelated input.
- [ ] Message codes are stable, with translations and clear fallbacks.
- [ ] Views display the right severity, in the right place, without duplicating messages.
- [ ] Errors on the current step do not lose the draft or unnecessarily block `back` navigation.
- [ ] Branches exist for action/service failures and data is re-validated upon saving.
- [ ] The UI has labels, specific explanations, accessibility support, and avoids leaking sensitive data.
- [ ] Tests verify field messages, global messages, locales, and state transitions.

**Key takeaway:** In Spring Web Flow, **field messages help fix the right data**, while **global messages help explain the state of an entire operation or screen**. `MessageContext` and `MessageBuilder` supply severity, source, and message code; the flow decides what happens next; views integrated with Spring MVC render the messages; and `MessageSource` resolves text by locale. Design all of these parts together so messages genuinely help users complete a multi-step journey.
