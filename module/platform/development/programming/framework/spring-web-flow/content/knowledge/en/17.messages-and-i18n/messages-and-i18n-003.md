# Creating Messages with MessageBuilder

When a user walks through a multi-step journey, the system needs to explain what just happened: a field input is wrong, a promo code expired, data was saved successfully, or a transaction could not complete. With **Spring Web Flow (SWF)**, these messages are typically tied to a **flow execution** navigated via `view-state`, `event`, and `transition`. If each action builds plain text strings and passes them back to a controller, the content becomes hard to reuse, hard to translate, and hard to display consistently across screens.

**`MessageBuilder`** in `org.springframework.binding.message` is a *fluent* builder for constructing messages: choosing severity, source, message code, arguments, and fallback text, then placing the message into Web Flow's `MessageContext`. It works together with Spring's `MessageSource` to support multiple languages.

This lesson focuses on **how to create messages with `MessageBuilder`**, from small examples to usage in validation and actions of a realistic flow. Related concepts around localization, scopes, and view rendering are covered to the extent needed to understand the outcome.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish `MessageBuilder`, `MessageResolver`, `MessageContext`, and `MessageSource`.
2. Create `info`, `warning`, `error`, and `fatal` messages when appropriate.
3. Specify `source` to link an error to a form field or create a global message.
4. Use `code`, `codes`, `arg`, `args`, and `defaultText` to support i18n.
5. Obtain `MessageContext` from `RequestContext`, `ValidationContext`, or the EL variable `messageContext`.
6. Add messages in validation/actions while keeping control over navigation behavior.
7. Read messages by source, test translation key resolution, and avoid common pitfalls.

## 2. Message Creation and Display Pipeline

A message passes through four components:

| Component | Responsibility | Typical API |
| --- | --- | --- |
| `MessageBuilder` | Records severity, source, code, arguments, and fallback | `new MessageBuilder().error()...build()` |
| `MessageResolver` | Describes how to look up text matching `Locale` and `MessageSource` | Result of `build()` |
| `MessageContext` | Receives and stores messages while the flow runs; provides query APIs | `addMessage(...)`, `getAllMessages()` |
| `MessageSource` | Reads text from message bundles by code and language | `messages.properties`, `messages_vi.properties` |

```mermaid
flowchart LR
    A["Action or Validator"] --> B["MessageBuilder"]
    B -->|"build()"| C["MessageResolver"]
    C -->|"addMessage(...)"| D["MessageContext"]
    E["MessageSource + Locale"] --> D
    D --> F["Resolved Message"]
    F --> G["View displays to user"]
```

Key point: **`build()` does not display the message by itself**. It creates a `MessageResolver`; the application must call `messageContext.addMessage(...)`. Afterward, the appropriate view rendering mechanism reads and presents the message.

Distinguish messages from events:

- `event="next"` or `event="cancel"` decides which event the flow handles.
- `MessageBuilder` builds the content so the user understands what happened.
- Adding `Severity.ERROR` to `MessageContext` **does not mean** the flow automatically jumps to an error state in every situation. Validation and actions must return appropriate results so Web Flow keeps the screen or transitions state.

## 3. Creating Your First Message

Suppose a booking form needs to report that the check-in date must be in the future:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public void validateCheckinDate(MessageContext messages) {
    messages.addMessage(
        new MessageBuilder()
            .error()
            .source("checkinDate")
            .defaultText("Check-in date must be in the future.")
            .build()
    );
}
```

Reading the snippet from left to right:

1. `new MessageBuilder()` creates a new builder.
2. `error()` selects error severity.
3. `source("checkinDate")` links the message to the `checkinDate` input field.
4. `defaultText(...)` provides text that can be used when no message code is configured or the code cannot be found.
5. `build()` produces a `MessageResolver`.
6. `addMessage(...)` adds the resolver to the message context managed by the flow.

Once resolved, the message can hold properties like:

```text
source   = "checkinDate"
severity = ERROR
text     = "Check-in date must be in the future."
```

Using `defaultText` directly is convenient for prototypes or rarely reused messages. For multilingual applications, prefer `code` and keep `defaultText` as a fallback.

## 4. Message Severities

`MessageBuilder` lets you choose severity using these methods:

| Method | Severity | When to use? |
| --- | --- | --- |
| `info()` | `Severity.INFO` | Draft saved confirmation, successful operation |
| `warning()` | `Severity.WARNING` | Data is still usable, but the user should pay attention |
| `error()` | `Severity.ERROR` | Invalid data, business constraint violation, cannot complete step |
| `fatal()` | `Severity.FATAL` | Critical failure, difficult to continue in the current state |

Example creating three different messages:

```java
MessageContext messages = /* obtained from flow RequestContext */;

messages.addMessage(new MessageBuilder()
    .info()
    .code("profile.draft.saved")
    .defaultText("Draft saved.")
    .build());

messages.addMessage(new MessageBuilder()
    .warning()
    .source("email")
    .code("profile.email.unverified")
    .defaultText("Email has not been verified yet.")
    .build());

messages.addMessage(new MessageBuilder()
    .error()
    .source("email")
    .code("profile.email.invalid")
    .defaultText("Invalid email.")
    .build());
```

In some older Web Flow references, examples call `warn()`; the **3.x** `MessageBuilder` API exposes `warning()`. When bringing code into a real project, check the Javadoc for your exact dependency version rather than copying examples verbatim from another version.

**Do not use `fatal()` for ordinary input errors.** `FATAL` exists in the API, but it neither turns exceptions into a recovery page nor replaces transaction rollback. Handle failures in actions/services and route errors explicitly.

## 5. `source`: Field-Specific or Screen-Wide Message?

The `source(Object source)` method identifies the object/source a message applies to. In forms, the most common value is a property name:

```java
// Field-attached error: can be shown right next to the input box.
messages.addMessage(new MessageBuilder()
    .error()
    .source("phoneNumber")
    .code("registration.phone.required")
    .defaultText("Please enter your phone number.")
    .build());

// General message: not attached to any specific field.
messages.addMessage(new MessageBuilder()
    .error()
    .code("registration.service.unavailable")
    .defaultText("The service is currently unavailable. Please try again.")
    .build());
```

This distinction has a clear effect at the presentation layer:

| Classification | `source` | Typical display location |
| --- | --- | --- |
| Field error | `"phoneNumber"` | Near the phone number input and error summary |
| Form-wide error | No source set | General form alert area |
| General info | No source set | Banner or status region |

For Web Flow to bind the error cleanly to the form, `source` should match the property path used by binding/view, such as `"address.postalCode"` if that is actually a valid model property path. `source` **does not create a field**, does not trigger validation, and does not guarantee the view knows where to display it; the view layer must read the corresponding messages.

## 6. `code` and `defaultText`: Preparing for i18n

Instead of embedding every UI sentence in Java, define stable message codes:

```java
messages.addMessage(new MessageBuilder()
    .error()
    .source("quantity")
    .code("checkout.quantity.overLimit")
    .arg(10)
    .defaultText("Quantity must not exceed 10.")
    .build());
```

When a suitable `MessageSource` is configured, the code `checkout.quantity.overLimit` is looked up in the message file for the current locale. Example placing bundles alongside the flow definition:

```text
WEB-INF/flows/checkout/
├── checkout-flow.xml
├── messages.properties
├── messages_vi.properties
└── messages_en.properties
```

Example file contents:

```properties
# messages.properties — default text
checkout.quantity.overLimit=Quantity must not exceed {0}.
checkout.saved=Your draft has been saved.
checkout.quantity.label=Quantity
```

```properties
# messages_vi.properties — Vietnamese
checkout.quantity.overLimit=Số lượng không được vượt quá {0}.
checkout.saved=Đã lưu bản nháp.
checkout.quantity.label=Số lượng
```

```properties
# messages_en.properties — English
checkout.quantity.overLimit=Quantity must not exceed {0}.
checkout.saved=Your draft has been saved.
checkout.quantity.label=Quantity
```

When the locale is `vi` and the argument is `10`, the expected output is:

> Số lượng không được vượt quá 10.

When the locale is `en`, the expected output is:

> Quantity must not exceed 10.

Spring Web Flow allows placing `messages.properties` in the flow definition directory; when using an application-wide message source, configure the corresponding `MessageSource` and ensure views/flows use the expected source. How locale is resolved may depend on Spring MVC/JSF integration and the application's i18n configuration.

**Note:** `defaultText` is a *fallback*. It does not require a configured `MessageSource`; if the code cannot be found, the fallback value may be used. For multilingual apps, a single-language hardcoded fallback is only a last-resort safety net, not a replacement for complete message bundles.

## 7. Passing Arguments: `arg`, `args`, and `resolvableArg`

Placeholders like `{0}`, `{1}` in bundles allow one message code to work with dynamic values.

### 7.1. `arg` and `args`

```java
messages.addMessage(new MessageBuilder()
    .warning()
    .code("checkout.stock.low")
    .arg("Pencil")
    .arg(2)
    .defaultText("Product {0} has only {1} left.")
    .build());
```

```properties
# messages_en.properties
checkout.stock.low=Product {0} has only {1} left.
```

Result with those arguments:

> Product Pencil has only 2 left.

You can write this concisely as `args("Pencil", 2)`. If `arg(...)` is called multiple times, arguments are appended in order; placeholder `{0}` uses the first argument.

### 7.2. `resolvableArg` Translates Field Names Too

In a sentence like "The Quantity field must be greater than 0", the label **Quantity** also needs translation. `resolvableArg` supplies an argument that can itself be looked up via `MessageSource`:

```java
messages.addMessage(new MessageBuilder()
    .error()
    .source("quantity")
    .code("checkout.field.mustBePositive")
    .resolvableArg("checkout.quantity.label")
    .defaultText("The {0} field must be greater than 0.")
    .build());
```

```properties
# messages_en.properties
checkout.field.mustBePositive=The {0} field must be greater than 0.
checkout.quantity.label=Quantity
```

With this configuration, the result is:

> The Quantity field must be greater than 0.

If you write `arg("checkout.quantity.label")` instead of `resolvableArg(...)`, the **raw key string** `checkout.quantity.label` may appear instead of the translated label. Use `resolvableArgs(...)` when multiple arguments also need resolution.

### 7.3. `codes` with Multiple Lookup Candidates

`codes(String...)` tries multiple codes in priority order:

```java
messages.addMessage(new MessageBuilder()
    .error()
    .source("email")
    .codes("registration.email.duplicate", "email.duplicate")
    .defaultText("Email is already in use.")
    .build());
```

If the project has a registration-specific code, that code is used; otherwise, it falls back to the shared code. This is helpful when the same error occurs across several flows but needs context-specific phrasing.

| Method | When to use | Example |
| --- | --- | --- |
| `code("...")` | Single i18n code | `checkout.saved` |
| `codes("a", "b")` | Prioritized fallback codes | `registration.email.duplicate` → `email.duplicate` |
| `arg(value)` | One variable to insert | Days, quantity |
| `args(a, b)` | Multiple plain variables | Product name, quantity |
| `resolvableArg("key")` | Argument that also needs translation | Form field label |
| `defaultText("...")` | Fallback text | When the code does not exist |

## 8. Obtaining `MessageContext` in the Right Place

`MessageContext` is a per-execution message context, not a global message store. Each action/validator must obtain the context of the active flow execution.

### 8.1. In an Action Receiving `RequestContext`

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.webflow.execution.RequestContext;

public class DraftAction {

    public void showNotice(RequestContext context) {
        context.getMessageContext().addMessage(
            new MessageBuilder()
                .info()
                .code("draft.reminder")
                .defaultText("You can resume your draft later.")
                .build()
        );
    }
}
```

On `RequestContext`, `getMessageContext()` is the direct access API. Do not instantiate `new DefaultMessageContext()` inside a running action and expect the flow's view to automatically know about that new context.

### 8.2. In a Validator Receiving `ValidationContext`

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.webflow.validation.ValidationContext;

public class ContactFormValidator {

    // Method name validateEnterContact matches view-state id="enterContact".
    public void validateEnterContact(ContactForm form,
                                     ValidationContext context) {
        MessageContext messages = context.getMessageContext();

        if (form.getEmail() == null ||
            form.getEmail().isBlank()) {
            messages.addMessage(new MessageBuilder()
                .error()
                .source("email")
                .code("contact.email.required")
                .defaultText("Please enter your email.")
                .build());
        }
    }
}
```

This is a validator pattern following Web Flow's naming convention. The application must declare a validator corresponding to the actual model and view-state. When a `view-state` specifies `model`, Web Flow performs binding and validation on applicable events; if validation fails, the view is re-rendered so the user can fix the data.

### 8.3. In Flow XML Expressions

Web Flow exposes the EL variable `messageContext`:

```xml
<view-state id="editProfile" model="profileForm">
    <transition on="save" to="reviewProfile">
        <evaluate expression="profileAction.checkBeforeReview(
                  profileForm, messageContext)" />
    </transition>
</view-state>
```

With this bean/action:

```java
public boolean checkBeforeReview(ProfileForm form,
                                 MessageContext messages) {
    if (!form.isContactConfirmed()) {
        messages.addMessage(new MessageBuilder()
            .error()
            .source("contact")
            .code("profile.contact.unconfirmed")
            .defaultText("Please confirm your contact information.")
            .build());
        return false;
    }
    return true;
}
```

In a **transition action** like this example, returning `false` prevents the transition from completing, so the user stays on `editProfile` and sees the error. This differs from merely adding an `error` message and assuming the flow will stop on its own.

## 9. Complete Example: Checking Inventory Before Leaving a Form

Suppose a checkout journey has three states:

```mermaid
flowchart TD
    A["editOrder"] -->|"next"| B{"Action checks inventory"}
    B -->|"valid / true"| C["reviewOrder"]
    B -->|"invalid / false"| D["MessageBuilder.error"]
    D --> A
    C -->|"confirm"| E["completed"]
```

**Step 1: Define the flow.**

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="orderDraft"
         class="com.example.checkout.OrderDraft" />

    <view-state id="editOrder" model="orderDraft">
        <transition on="next" to="reviewOrder">
            <evaluate expression="stockAction.checkAvailability(
                      orderDraft, messageContext)" />
        </transition>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="reviewOrder">
        <transition on="back" to="editOrder" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

In a real application, `confirm` must call a service to save the order and handle transactions; this XML example only illustrates message handling before the review step.

**Step 2: Implement the action with business error handling.**

```java
package com.example.checkout;

import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

public final class StockAction {

    private final StockService stockService;

    public StockAction(StockService stockService) {
        this.stockService = stockService;
    }

    public boolean checkAvailability(OrderDraft draft,
                                     MessageContext messages) {
        StockCheck result = stockService.check(draft);

        if (!result.available()) {
            messages.addMessage(new MessageBuilder()
                .error()
                .source("quantity")
                .code("checkout.stock.insufficient")
                .arg(result.remaining())
                .defaultText("Insufficient stock. Only {0} items remain.")
                .build());
            return false;
        }

        return true;
    }
}
```

Here, `StockService` and `StockCheck` are domain types defined by the application; for instance, `StockCheck` provides `available()` and `remaining()`. `StockAction` must be registered as a Spring bean named `stockAction` so the XML expression can resolve it.

**Step 3: Declare bundles by language.**

```properties
# messages_vi.properties
checkout.stock.insufficient=Số lượng trong kho không đủ. Còn {0} sản phẩm.
```

```properties
# messages_en.properties
checkout.stock.insufficient=Insufficient stock. Only {0} items remain.
```

When the user requests a quantity exceeding inventory, the action adds a message with `source="quantity"` and returns `false`. When stock is sufficient, the action returns `true` so the transition to `reviewOrder` proceeds. Adding a message **does not modify `orderDraft`**, nor does it replace re-checking inventory when confirming the order.

### 9.1. One Field Message and One General Message

Sometimes two levels of explanation are needed: attach an error to a specific field and show overarching guidance above:

```java
messages.addMessage(new MessageBuilder()
    .error()
    .source("quantity")
    .code("checkout.quantity.invalid")
    .defaultText("Invalid quantity.")
    .build());

messages.addMessage(new MessageBuilder()
    .warning()
    .code("checkout.reviewBeforeRetry")
    .defaultText("Please review your order before continuing.")
    .build());
```

The view layer decides whether to display both or only what is needed. Avoid repeating the same sentence across multiple areas so users can easily spot the primary error.

## 10. Reading and Displaying Messages

`MessageContext` supports the following operations:

```java
MessageContext messages = context.getMessageContext();

// All resolved messages ready for presentation.
Message[] all = messages.getAllMessages();

// Only messages attached to a specific field.
Message[] emailMessages = messages.getMessagesBySource("email");

// Are there any error-level messages?
boolean hasErrors = messages.hasErrorMessages();
```

Corresponding imports:

```java
import org.springframework.binding.message.Message;
import org.springframework.binding.message.MessageContext;
```

A resolved `Message` provides `getSource()`, `getText()`, and `getSeverity()`. The view layer can group by source and severity to render them:

| Source | Severity | Suggested presentation |
| --- | --- | --- |
| `email` | `ERROR` | Message next to the Email field |
| `quantity` | `WARNING` | Warning next to Quantity |
| No source | `INFO` | Screen-wide notification |
| No source | `ERROR` | Global error banner |

Web Flow integrates messages into view rendering and can preserve messages across redirects within a flow. However, **exact presentation** depends on the view framework:

- With **JSF** integrated with Web Flow, messages can be forwarded into `FacesContext` and output via `<h:messages />` or `<h:message />`.
- With **Spring MVC/JSP or Thymeleaf**, check your view model, binding adapter, and tags/components in use. Do not assume every view template automatically receives a variable named `messages` holding `MessageContext`.
- With **Ajax and fragment rendering**, ensure the re-rendered fragment actually includes the message display region after the action runs.

When rendering content from message arguments, **HTML-escape** according to template rules. Never treat messages derived from user input as trusted HTML.

### 10.1. Do Not Arbitrarily Clear the Entire Message Context

The `clearMessages()` API deletes all recorded messages. That is a heavy-handed operation that can wipe out validation errors created by another action. Only call it when there is an explicit rule for refreshing the message area; do not place it inside a logging utility or shared helper action.

Some flows can revisit the same `view-state` multiple times. If an action adds the same reminder every time the state is entered, users may see duplicate messages. When designing, decide which events should create messages and when the view is re-rendered.

## 11. Manually Created Messages vs. Automatic Binding Errors

When a `view-state` has a `model`, Web Flow binds request data into the model before transitioning. If an input value cannot be converted, Web Flow can automatically generate messages from binding errors without requiring you to construct a `MessageBuilder` for every type conversion failure.

For example, if the `Booking` model has a `checkinDate` property and the user enters a non-date string, Web Flow can look up a specific key in the message bundle:

```properties
booking.checkinDate.typeMismatch=Check-in date must match the yyyy-MM-dd format.
```

If no specific key exists, the framework can try a generic key:

```properties
typeMismatch=Field {0} has an invalid value type.
```

This is an **automatically generated binding error**, distinct from business messages such as "Check-in date must be after check-out date":

```java
messages.addMessage(new MessageBuilder()
    .error()
    .source("checkinDate")
    .code("booking.checkinDate.mustBeFuture")
    .defaultText("Check-in date must be in the future.")
    .build());
```

For multi-step forms, divide responsibilities cleanly:

1. **Binding:** converts request strings into model types; produces type/format errors.
2. **Validation:** checks single-field or cross-field constraints.
3. **Action/service:** checks business rules and external conditions such as inventory, permissions, and transaction status.
4. **MessageBuilder:** describes errors/warnings/info at any layer permitted to write to `MessageContext`.

## 12. Common Mistakes

### 12.1. Calling `build()` and Forgetting `addMessage(...)`

```java
// Only builds a resolver; the flow has not received the message.
new MessageBuilder().error()
    .defaultText("Cannot continue.")
    .build();

// Correct: add the resolver to the context.
messages.addMessage(new MessageBuilder().error()
    .defaultText("Cannot continue.")
    .build());
```

### 12.2. Using a `source` That Does Not Match the Model

If the form has property `emailAddress` but you pass `source("email")`, the system may not display the error in the expected spot. Match the field name/property path used in the view.

### 12.3. Using `error()` and Expecting the Transition to Stop Automatically

`MessageBuilder.error()` only selects the message severity. In a custom transition action, return an appropriate result such as `false` to block the state change, or use Web Flow's standard validation mechanism.

### 12.4. Adding a Message at Flow End and Assuming Another Page Will Have It

Messages belong to the flow execution lifecycle. Once a flow ends and redirects to a controller or another top-level flow, do not assume the old `MessageContext` exists on the new page. If you want to show a message after leaving the flow, choose an appropriate transfer mechanism such as MVC flash attributes or flow output values.

### 12.5. Translating the Message Template While Leaving Arguments Untranslated

`.code("field.invalid").arg("Internal field name")` can produce half-translated sentences. Use `resolvableArg` for labels requiring i18n and define matching translation keys in your bundles.

### 12.6. Putting Sensitive Data into Messages

Never pass passwords, OTP codes, tokens, card numbers, or exception stack traces to `arg(...)`/`defaultText(...)`. Messages communicate with end users; technical logs must be handled separately with proper access controls and detail levels.

### 12.7. Reusing One `MessageBuilder` Across Multiple Messages

The builder retains added directives, especially `codes` and `args`. Use `new MessageBuilder()` for **each message** to avoid carrying over arguments or severities from a previous build. Never store a mutable builder in a singleton service.

### 12.8. Assuming the Wrong Framework Version Defaults

Spring Web Flow has multiple release branches. In the 3.x API, the warning builder method is `warning()`; a few older documentation snippets use `warn()`. Always check the Javadoc for your exact dependency version if your IDE reports a missing method.

## 13. Testing Messages

You need to test **content**, **source**, **severity**, **resolved code**, and related **flow behavior**.

### 13.1. Testing `MessageBuilder` with `DefaultMessageContext`

JUnit 5 example:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.binding.message.DefaultMessageContext;
import org.springframework.binding.message.Message;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.Severity;

class MessageBuilderTest {

    @Test
    void recordsErrorForEmailField() {
        DefaultMessageContext messages = new DefaultMessageContext();

        messages.addMessage(new MessageBuilder()
            .error()
            .source("email")
            .defaultText("Invalid email.")
            .build());

        assertTrue(messages.hasErrorMessages());
        assertEquals(1, messages.getMessagesBySource("email").length);

        Message actual = messages.getAllMessages()[0];
        assertEquals("email", actual.getSource());
        assertEquals(Severity.ERROR, actual.getSeverity());
        assertEquals("Invalid email.", actual.getText());
    }
}
```

`new DefaultMessageContext()` suits tests that only verify `defaultText`; the no-arg constructor without a `MessageSource` **cannot fully test i18n code resolution**.

### 13.2. Testing Localization by Locale

You can test `MessageResolver` directly with `StaticMessageSource`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.binding.message.Message;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageResolver;
import org.springframework.context.support.StaticMessageSource;

class LocalizedMessageTest {

    @Test
    void resolvesExpectedLanguage() {
        StaticMessageSource source = new StaticMessageSource();
        source.addMessage("checkout.stock.low",
                Locale.forLanguageTag("vi"),
                "Chỉ còn {0} sản phẩm.");
        source.addMessage("checkout.stock.low",
                Locale.ENGLISH,
                "Only {0} items left.");

        MessageResolver resolver = new MessageBuilder()
            .warning()
            .code("checkout.stock.low")
            .arg(3)
            .defaultText("Stock is low.")
            .build();

        Message vi = resolver.resolveMessage(
                source, Locale.forLanguageTag("vi"));
        Message en = resolver.resolveMessage(source, Locale.ENGLISH);

        assertEquals("Chỉ còn 3 sản phẩm.", vi.getText());
        assertEquals("Only 3 items left.", en.getText());
    }
}
```

This test is isolated from HTTP/session, making it easy to verify `code` and `arg`. For real applications, integration tests are needed to ensure the flow receives the user's locale and loads the right bundles.

### 13.3. Test Matrix for a Multi-Step Flow

| Case | Action | What to verify |
| --- | --- | --- |
| Blank email | Submit form | `ERROR` attached to `source="email"` |
| Valid data | Submit form | No errors remain blocking navigation |
| Insufficient stock | Event `next` | Action returns `false`, stays on form, message includes remaining count |
| Mild warning | Valid user action with advisory | `WARNING` renders, does not automatically block flow |
| Vietnamese locale | Using code `checkout.stock.low` | Sentence translated into Vietnamese |
| English locale | Same code and args | Sentence translated into English |
| Missing translation code | Key absent from bundle | `defaultText` is used |
| Two fields have distinct errors | Submit together | Separately retrievable via `getMessagesBySource(...)` |
| View re-rendered via Ajax | Fragment update event | Message area updates when fragment re-renders |
| Top-level flow finishes | Redirect to another part of app | Does not rely on the finished flow's message context |

## 14. Self-Practice Exercise

Build a `register-account` flow having a `view-state` `enterAccount` with a form containing `email`, `password`, `confirmPassword`:

1. When email is empty, add `ERROR` with `source="email"` and `code="account.email.required"`.
2. When password is short, add `ERROR` with `source="password"`; pass the minimum length via `arg(...)`.
3. When password and confirmation do not match, add an error to `confirmPassword`.
4. If the email is valid but belongs to a policy-restricted domain, add a `WARNING` and clearly decide whether to allow continuing.
5. When the user completes the save-draft step, add `INFO` with `code="account.draft.saved"`.
6. Write `messages_vi.properties` and `messages_en.properties`.
7. Test an error message in Java, a locale translation case, and a transition blocked by a business error.

Suggested builder call:

```java
messages.addMessage(new MessageBuilder()
    .error()
    .source("password")
    .code("account.password.tooShort")
    .arg(12)
    .defaultText("Password must be at least {0} characters.")
    .build());
```

When reviewing your solution, ask yourself: does the message have the right `source`, was it added to `MessageContext`, is the key present in the bundles, do the action/validation keep the user on the view-state when errors occur, and do any arguments expose sensitive info?

## 15. Takeaways

- **`MessageBuilder` creates a `MessageResolver`; `MessageContext.addMessage(...)` is what records the message for the flow.**
- Pick `info()`, `warning()`, `error()`, or `fatal()` according to meaning; severity does not replace navigation logic.
- Use `source("fieldName")` for field errors; omit `source` when creating a general message.
- Use `code(...)`/`codes(...)` for bundle lookup and `defaultText(...)` for fallback; use `arg(...)`/`args(...)` for variables and `resolvableArg(...)` for labels needing translation.
- Obtain `MessageContext` via `RequestContext`, `ValidationContext`, or the EL variable `messageContext` in Web Flow XML.
- With multi-step validation, coordinate messages with binding/validation and action results, while ensuring views know how to display them.
- Test text, severity, source, locale, and state-retention or state-transition behavior.

### References

- [Spring Web Flow Reference Guide 3.0.2 — Working with Messages, section 13.12](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_working_with_messages)
- [Spring Web Flow 3.0.1 — MessageBuilder API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/message/MessageBuilder.html)
- [Spring Web Flow 3.0.1 — MessageContext API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/message/MessageContext.html)
- [Spring Web Flow 3.0.1 — DefaultMessageContext API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/message/DefaultMessageContext.html)
