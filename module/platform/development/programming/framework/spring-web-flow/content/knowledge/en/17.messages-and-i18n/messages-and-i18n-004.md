# Message Codes, Arguments, and Fallback Content

In a **Spring Web Flow (SWF)** application, a user can fill out a form, hit a type conversion error, return to a `view-state`, receive a low-capacity warning, and then confirm a booking. Screens must display meaningful messages in the **user's language**, even when a translation for a specific key is missing. Hardcoding a Vietnamese string in a service makes expanding to English, editing copy, or testing difficult. The solution is to use **message codes**, **arguments**, and **fallback/default text**.

This lesson belongs to the **Messages and Internationalization** chapter of the `SPRING_WEB_FLOW` module. The focus is on Web Flow's `MessageContext` and `MessageBuilder` APIs, Spring `MessageSource` integration, organizing `messages.properties` for a flow, and verifying messages after validation, redirects, locale switches, or missing keys. Examples assume **Java 17 + Spring Framework 6.x + Spring Web Flow 3.x + Spring MVC**; for SWF 2.5 or 4.x, check the Javadoc for your exact version when applying.

> In this lesson, "message code" means a **translation lookup key**, such as `booking.visitDate.required`. It is not an auth token, CSRF token, session ID, or execution key.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain the roles of **message codes, message arguments, locale, and default text**.
2. Record messages with `info`, `warning`, and `error` severities and attach them to fields via `MessageContext`.
3. Use `MessageBuilder.code`, `codes`, `arg`, `resolvableArg`, and `defaultText`.
4. Organize bundles into `messages.properties`, `messages_vi.properties`, and `messages_en.properties` per flow or using a shared application `MessageSource`.
5. Understand fallback ordering across specific codes, generic codes, locale translations, and default text, while identifying configuration-dependent aspects.
6. Configure and test `typeMismatch` errors automatically generated during form binding.
7. Ensure messages appear in the right language after redirects, when users switch locales, open multiple tabs, or encounter business errors.

## 2. Four Components of a Localized Message

Consider the message when a user selects a past date `2026-02-28`:

| Component | Example value | Responsibility |
| --- | --- | --- |
| **Code** | `booking.visitDate.notFuture` | Stable key for looking up translations |
| **Arguments** | `"2026-02-28"` | Request-specific data, inserted into `{0}` |
| **Locale** | `vi-VN` or `en-US` | Determines language and formatting |
| **Default text** | `The selected date is invalid.` | Content used when the code is not found in the message source |

One code can produce different sentences:

~~~properties
# messages_vi.properties
booking.visitDate.notFuture=Ngày {0} phải sau hôm nay.
~~~

~~~properties
# messages_en.properties
booking.visitDate.notFuture=The date {0} must be after today.
~~~

Placeholder `{0}` is substituted into the translation by index, without hardcoding string concatenation in Java. With the same code and value, the output depends on the locale:

| Locale | Illustrative output |
| --- | --- |
| `vi-VN` | Ngày 2026-02-28 phải sau hôm nay. |
| `en-US` | The date 2026-02-28 must be after today. |

This example only illustrates parameter substitution; whether a specific date is valid is decided by the **validator at request time**. Messages do not perform validation.

## 3. Path of a Message in Web Flow

~~~mermaid
flowchart LR
    A["HTTP request / event next"] --> B["View-state binding"]
    B --> C["Validator / Action"]
    C --> D["MessageBuilder: code + args + defaultText"]
    D --> E["Flow MessageContext"]
    E --> F["MessageSource / bundle by Locale"]
    F --> G["Resolved Message"]
    G --> H["Render field error, warning, or info"]
~~~

**`MessageContext`** is the area recording messages emitted during a flow execution. It can hold messages from validators, actions, and binding errors produced by the framework. According to Web Flow documentation, messages in the context **are preserved across flow redirects** so the target view can render them; however, it is not a permanent message store. When the execution ends, expires, or the view is no longer applicable, the application needs another way to present results.

**`MessageBuilder`** only describes how to construct a message; once added to `MessageContext`, the message is resolved using the configured `MessageSource`. This separates **business logic deciding errors** from **language content**.

### 3.1. Distinguishing Easily Confused Mechanisms

| Mechanism | Purpose | Example |
| --- | --- | --- |
| `MessageContext` (Web Flow) | Message collection during flow processing | "Invalid check-in date" attached to a field |
| `MessageSource` (Spring) | Resolves content by code/arguments/locale | `booking.visitDate.required` → English/Vietnamese sentence |
| `resourceBundle` (Web Flow EL) | Access bundles from flow/view | Look up titles, labels, or static messages |
| `flashScope` (Web Flow) | Short-lived scope for data across a render | A status string stored for the next view |
| Flash attributes (Spring MVC) | Pass model attributes across an MVC redirect | Message after a controller POST |
| `BindingResult` (Spring MVC) | Model binding/validation results | `typeMismatch` or `NotBlank` |

Do not treat these as the same object. `MessageContext` has Web Flow's own redirect-preservation behavior; you do not need to copy every message into `HttpSession` or MVC flash attributes.

## 4. Severity and Display Location

Web Flow primarily uses three severity groups for UI messages:

| Severity | Builder API | When to use | Suggested presentation |
| --- | --- | --- | --- |
| Info | `info()` | Request received, draft saved successfully | Normal status notice |
| Warning | `warning()` | Service nearly full, price may change | Highlight risk and next step |
| Error | `error()` | Malformed date, required field blank | Place near field and error summary |

The `MessageBuilder` Javadoc also includes `fatal()`; check the API and rendering strategy of your SWF version before adopting this special severity level. In typical form flows, the three levels above suffice.

**Attach a source** so errors appear in the right place. For example, `source("visitDate")` lets the view find errors for the `visitDate` field, while messages without a source usually fit a general banner. Source is a **field or object identifier**, not an i18n code; `source("visitDate")` and `code("booking.visitDate.required")` serve different roles.

## 5. Core Methods of MessageBuilder

| API | Meaning | Example |
| --- | --- | --- |
| `code("booking.required")` | Adds a single lookup code | Missing data error |
| `codes("booking.date.required", "booking.required")` | Adds multiple codes in priority order | Specific first, generic second |
| `arg(value)` / `args(values...)` | Passes regular data into `{0}`, `{1}` | Date, seat count, booking code |
| `resolvableArg("booking.field.visitDate")` | Argument is also resolved as a translation code | Field name "visit date" |
| `defaultText("...")` | Fallback text if codes cannot be resolved | Meaningful sentence when translation is missing |
| `source("visitDate")` | Attaches message to a field | Error shown next to input |
| `info()` / `warning()` / `error()` | Selects severity | Banner/field error |
| `build()` | Produces a `MessageResolver` to add to context | `messageContext.addMessage(...)` |

A valid Java snippet using the API, assuming it sits inside a method receiving `MessageContext messages`:

~~~java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;

messages.addMessage(new MessageBuilder()
    .error()
    .source("visitDate")
    .codes("booking.visitDate.required", "booking.form.required")
    .resolvableArg("booking.field.visitDate")
    .defaultText("Please enter a visit date.")
    .build());
~~~

In this example, the resolver tries `booking.visitDate.required` first; if missing, it tries `booking.form.required`. The first argument is resolved from `booking.field.visitDate` when needed, so the generic translation can say "The visit date field is required". If none of the codes resolve, `defaultText` is the last resort.

### 5.1. How Does `arg` Differ from `resolvableArg`?

When passing:

~~~java
.arg("booking.field.visitDate")
~~~

then `{0}` is normally the **literal string** `booking.field.visitDate`. But with:

~~~java
.resolvableArg("booking.field.visitDate")
~~~

Spring can look up that key itself via `MessageSource` to get "visit date" or "ngày tham gia". This technique is useful when writing **one generic message shared across multiple fields**.

If the argument is a count `2` or a generated order code, use `arg(2)` or `arg(bookingCode)`. Do not use `resolvableArg` for arbitrary user input strings: arbitrary values are not message codes and can produce unpredictable results.

### 5.2. Multiple Ordered Arguments

~~~properties
booking.capacity.limit=At most {0,number,integer} guests can join {1}.
~~~

~~~java
messages.addMessage(new MessageBuilder()
    .warning()
    .code("booking.capacity.limit")
    .arg(4)
    .arg("Workshop A")
    .defaultText("Guest count exceeds the limit.")
    .build());
~~~

`{0}` is the number `4`, and `{1}` is the service name. Reordering placeholders in translations must preserve each argument's meaning; document the "argument contract" for every parameterized code.

## 6. Message Code Naming Conventions

Use keys with **stable semantics**, for example:

| Category | Example | Context |
| --- | --- | --- |
| Labels and titles | `booking.review.title` | Review screen heading |
| Field label | `booking.field.visitDate` | Name of the visit date field |
| Specific validation | `booking.visitDate.required` | Date is required |
| Generic validation | `booking.form.required` | Any field is missing |
| Binding error | `booking.visitDate.typeMismatch` | Cannot parse date |
| Business rule | `booking.slot.unavailable` | Service is out of capacity |
| Success | `booking.confirmed` | Reservation confirmed |
| System | `common.error.unexpected` | General retryable error |

Name codes by **module/feature + meaning + kind**, not by the translated wording. For example, `booking.confirmed` remains valid even if copy editors change the wording from "Confirmed" to "Reservation successful".

Field-attached codes should match binder naming or be intentionally mapped by an adapter. Generic codes should be reused carefully, avoiding a single `error` code for everything that leaves users confused.

Never use arbitrary request data as a message code: a key must come from **codes defined in source code or controlled policy**, while dynamic data passes through arguments.

## 7. Organizing Message Bundles by Flow and Application

Spring Web Flow supports **per-flow bundles**: place `messages.properties` files next to the flow definition file, for example:

~~~text
src/main/resources/
  flows/
    booking/
      booking-flow.xml
      messages.properties
      messages_vi.properties
      messages_en.properties
  messages.properties
  messages_vi.properties
  messages_en.properties
~~~

The group in `flows/booking/` is the **flow bundle**, discovered by Web Flow by the convention described in the reference guide. The group at the classpath root is typically the **application-wide bundle** configured by Spring Boot/Spring MVC. When keys can come from multiple sources, exact lookup order and fallback depend on how the registry, `MessageSource`, and parent sources are configured; write tests for your keys rather than guessing precedence.

### 7.1. Root Bundle — `flows/booking/messages.properties`

The root bundle can hold fallback content in the product's default language. This example chooses **English** to make it obvious when a Vietnamese key is missing:

~~~properties
booking.review.title=Review reservation
booking.field.visitDate=visit date
booking.field.email=email address
booking.visitDate.required=Please enter a visit date.
booking.form.required=The {0} field is required.
booking.visitDate.notFuture=The date {0} must be in the future.
booking.slot.unavailable=No places are available for {0}.
booking.capacity.limit=At most {0,number,integer} guests can join {1}.
booking.confirmed=Reservation {0} was confirmed.
booking.remaining=Only {0,number,integer} places remain.
booking.visitDate.typeMismatch=Enter the date using yyyy-MM-dd.
typeMismatch=The {0} field has an invalid value.
common.error.unexpected=We could not finish the request. Please try again.
~~~

### 7.2. Vietnamese — `flows/booking/messages_vi.properties`

~~~properties
booking.review.title=Xem lại đặt chỗ
booking.field.visitDate=ngày tham gia
booking.field.email=địa chỉ email
booking.visitDate.required=Vui lòng nhập ngày tham gia.
booking.form.required=Trường {0} là bắt buộc.
booking.visitDate.notFuture=Ngày {0} phải sau hôm nay.
booking.slot.unavailable=Dịch vụ {0} hiện không còn chỗ.
booking.capacity.limit=Tối đa {0,number,integer} khách được tham gia {1}.
booking.confirmed=Đã xác nhận đặt chỗ {0}.
booking.remaining=Chỉ còn {0,number,integer} chỗ.
booking.visitDate.typeMismatch=Ngày phải theo dạng yyyy-MM-dd.
typeMismatch=Giá trị của trường {0} không đúng định dạng.
common.error.unexpected=Không thể hoàn tất yêu cầu. Hãy thử lại.
~~~

### 7.3. English — `flows/booking/messages_en.properties`

If your product has English regional variants that need customization, add `messages_en.properties` (for instance, replacing "reservation" with "booking"). If no variant is needed, **an English root bundle suffices for basic fallback**. You can add `messages_en_US.properties` or `messages_vi_VN.properties` for regional phrasing, but only when needed.

**Always include `messages.properties`**, even if most text lives in language-specific files. Spring Boot auto-configures the global message source only when it finds a default bundle at the specified basenames; Web Flow also recommends a default bundle per flow.

### 7.4. Shared Bundles with Spring Boot

Example `application.properties`:

~~~properties
spring.messages.basename=messages
spring.messages.encoding=UTF-8
spring.messages.fallback-to-system-locale=false
~~~

`spring.messages.basename` applies to the message source auto-configured by **Spring Boot**, not a required path for Web Flow to find bundles placed beside flow XML. If the application uses both, check where keys are resolved on name collisions and where `defaultText` applies.

Disabling `fallback-to-system-locale` prevents production servers from accidentally using an OS locale that differs from application policy. This setting affects the Boot-managed message source; verify separately if a flow builds another message source hierarchy.

## 8. Understanding Fallback Layers Accurately

"Fallback" can occur along **two distinct axes**: trying **alternative codes** and trying **alternative bundles/locales**. Only after code lookup fails does `defaultText` apply.

~~~mermaid
flowchart TD
    A["MessageBuilder.codes(specificCode, genericCode)"] --> B{"Specific code in message source?"}
    B -->|"Yes"| C["Resolve by Locale and substitute args"]
    B -->|"No"| D{"Generic code in message source?"}
    D -->|"Yes"| C
    D -->|"No"| E{"defaultText provided?"}
    E -->|"Yes"| F["Display defaultText"]
    E -->|"No"| G["Depends on MessageSource/config: missing message error or raw key"]
    C --> H["Render message"]
    F --> H
~~~

This diagram simplifies code-level lookup. For **each code**, `MessageSource` may look up translations through a specific locale, a less specific locale, and the default bundle depending on its implementation/configuration. Thus the actual lookup order is a combination of the **code list**, the **locale fallback chain**, and any **message source hierarchy**.

### 8.1. Fallback by Code Specificity

~~~java
new MessageBuilder()
    .error()
    .source("visitDate")
    .codes("booking.visitDate.required", "booking.form.required")
    .resolvableArg("booking.field.visitDate")
    .defaultText("Please enter a visit date.")
    .build();
~~~

If `booking.visitDate.required` exists, the specific message is chosen. If the specific key is missing but `booking.form.required` exists, the generic sentence with the resolved field name is used. Only when **both codes fail to resolve** is `defaultText` used.

**Warning:** if the generic code exists in the English root bundle while the specific code is missing from `messages_vi.properties`, rendering may fall back to English on the specific code before reaching the Vietnamese generic code, depending on how the source merges bundles and resolves locales. Therefore, **test the exact precedence order**, especially with multiple basenames or parent message sources.

### 8.2. Fallback by Locale

For locale `vi-VN`, bundle sources by convention may search:

~~~text
messages_vi_VN.properties   (if present)
messages_vi.properties      (if present)
messages.properties         (root bundle)
~~~

Other regional variants like `en-GB` or `en-US` follow analogous fallback chains. Whether lookup falls back to the JVM default locale, a parent message source, or another basename depends on configuration; do not assume one universal order applies to every application.

For example, when `booking.confirmed` is present in the Vietnamese bundle, `vi-VN` users see the Vietnamese sentence. If a key has not been translated yet, the system can fall back to the English text in the root bundle. This is a **safety fallback to avoid blank output**; the product goal remains translating all keys shown in critical journeys.

### 8.3. `defaultText` and `MessageSource.getMessage`

Spring's `MessageSource` provides two important forms:

~~~java
import java.util.Locale;
import org.springframework.context.MessageSource;

// Returns the supplied fallback if the key is not found.
String label = messageSource.getMessage(
    "booking.field.unknown", null, "Data field", Locale.forLanguageTag("vi-VN"));

// Form without fallback: may throw NoSuchMessageException.
String title = messageSource.getMessage(
    "booking.review.title", null, Locale.forLanguageTag("vi-VN"));
~~~

In Web Flow, `MessageBuilder.defaultText` acts as the fallback for a message resolver. Without `defaultText`, if a key cannot be resolved, behavior can result in a missing-message exception or an exposed raw code depending on `MessageSource` configuration. Do not leave critical messages up to chance.

### 8.4. Never Treat Raw Codes as End-User Messages

Spring message source's `useCodeAsDefaultMessage` setting uses the code itself as fallback text. That mode is helpful during development to spot missing keys, but production should have proper translations or clear fallback messages. Showing `booking.slot.unavailable` does not tell users what to do.

## 9. Arguments, MessageFormat, and Quote Pitfalls

Spring commonly uses `java.text.MessageFormat` syntax when formatting messages with arguments:

| Syntax | Meaning | Example |
| --- | --- | --- |
| `{0}` | First argument | `bookingCode` |
| `{1}` | Second argument | `serviceName` |
| `{0,number,integer}` | Locale-formatted integer | `2` |
| `{0,number,#,##0.00}` | Number with pattern | `1250.5` |
| `{0,date,short}` | Locale-formatted date (with compatible date type) | `java.util.Date` |

### 9.1. Example of a Stable Parameter Contract

~~~properties
booking.confirmed=Reservation {0} was confirmed.
booking.capacity.limit=At most {0,number,integer} guests can join {1}.
~~~

~~~java
messages.addMessage(new MessageBuilder()
    .info()
    .code("booking.confirmed")
    .arg("BK-2027-001")
    .defaultText("Reservation has been confirmed.")
    .build());
~~~

If `BK-2027-001` changes to another ID, only the argument changes; translations stay untouched. When there are multiple arguments, API docs must clearly state their order and types. For example:

~~~text
booking.capacity.limit:
  {0} = maximumGuests (Integer)
  {1} = serviceTitle  (String)
~~~

Do not pass `LocalDate` directly to a `{0,date}` pattern and assume `MessageFormat` can handle it: some formatters require types compatible with `java.util.Date`. With `java.time`, format with `DateTimeFormatter`/Spring Formatter before passing, or use a formatter configured for that object type. Always use the expected locale when formatting.

### 9.2. Single Quotes, Braces, and Dynamic Content

`MessageFormat` treats a single quote `'` as an escape character in many places. If a sentence contains an apostrophe, you sometimes must write **two consecutive single quotes** in the pattern:

~~~properties
# When MessageFormat processes a pattern with arguments:
booking.example=It''s time to confirm {0}.
~~~

That message renders as "It's time to confirm ..." when formatted. For a message without arguments, pattern parsing can vary depending on `alwaysUseMessageFormat`; test with your actual `MessageSource` configuration. When literal curly braces are needed, follow `MessageFormat` escaping rules rather than assuming `{` and `}` are always preserved verbatim.

If translations contain apostrophes, numbers, percentages, or currencies, test them **after resolution** rather than merely comparing strings inside properties files.

### 9.3. Separating Formatting Data from Untrusted Content

Arguments may come from users, such as a service name they created. Translations are **trusted templates** in source code; arguments are **untrusted data** and must be escaped when inserted into HTML, attributes, JavaScript, or URLs. Do not build raw HTML from `message.text` and inputs and render it unescaped.

Never pass passwords, session IDs, access tokens, addresses, or unnecessary sensitive details as arguments. For permission errors, avoid exposing details of someone else's record.

## 10. Message Codes for Auto-Generated Web Flow Binding Errors

Web Flow can automatically generate errors when form data cannot bind to a Java property, such as entering `"abc"` for guest count or `"tomorrow"` for a `LocalDate`. For `typeMismatch` conversion errors, the reference describes a lookup strategy prioritizing keys tied to **model name and property**, then falling back to generic keys.

For example, with class `Booking` having property `visitDate`:

~~~properties
# Specific error for a field/model:
booking.visitDate.typeMismatch=Enter the date using yyyy-MM-dd.

# Generic error; field name is passed as argument {0}:
typeMismatch=The {0} field has an invalid value.
~~~

| When | Key typically tried | Expected content |
| --- | --- | --- |
| `Booking.visitDate` receives invalid type string | `booking.visitDate.typeMismatch` | Enter the date using yyyy-MM-dd. |
| No specific key present | `typeMismatch` | The [field name] field has an invalid value. |

**Key names must match the error code generation mechanism of your actual version/model.** If the class is `BookingForm`, the object/model short name may differ from `booking`, changing the specific key. Beyond Web Flow's error code resolver, Spring MVC Bean Validation can also emit codes from specific to generic via `MessageCodesResolver`. Inspect the actual codes in `BindingResult`/`MessageContext` rather than guessing key names in properties files.

### 10.1. Conversion Errors vs. Business Validation Errors

| Error | Where detected | Example message code |
| --- | --- | --- |
| Date cannot be parsed | Binder/conversion | `booking.visitDate.typeMismatch` |
| Date has valid type but is in the past | Validator | `booking.visitDate.notFuture` |
| Guest count is 0 | Bean/business validation | `booking.guests.minimum` |
| Slot just ran out of space | Service | `booking.slot.unavailable` |
| No permission to view draft | Authorization | `common.error.accessDenied` |

Do not force every error into `typeMismatch`. Each category needs an appropriate message so users know whether to **fix input format**, **pick another service**, or **sign in/retry**.

### 10.2. Required Binding and Bean Validation

In XML:

~~~xml
<view-state id="details" view="booking/details" model="booking">
    <binder>
        <binding property="visitDate" required="true"/>
    </binder>
    <transition on="next" to="review"/>
</view-state>
~~~

`required="true"` is a binder constraint on the field; alongside it, `@NotNull` or a custom validator may produce its own codes and messages. Do not assume required errors always share the same key as `typeMismatch` or always use `NotNull`. Check the actual generated error codes to configure the right keys and avoid showing **two identical errors** for the same issue.

## 11. Complete Example of a Flow and Message-Emitting Action

Suppose a booking flow has model `Booking` with `LocalDate visitDate` and `String confirmationCode`. A validator checks the date, and a service decides whether capacity remains.

### 11.1. Java Action Creating Message Codes and Fallbacks

~~~java
package com.example.booking.flow;

import java.time.Clock;
import java.time.LocalDate;
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.message.MessageContext;
import org.springframework.stereotype.Service;

@Service("bookingMessages")
public class BookingMessageActions {
    private final Clock clock;

    public BookingMessageActions(Clock clock) {
        this.clock = clock;
    }

    public boolean validateVisitDate(Booking booking, MessageContext messages) {
        LocalDate date = booking.getVisitDate();
        if (date == null) {
            messages.addMessage(new MessageBuilder()
                .error()
                .source("visitDate")
                .codes("booking.visitDate.required", "booking.form.required")
                .resolvableArg("booking.field.visitDate")
                .defaultText("Please enter a visit date.")
                .build());
            return false;
        }

        if (!date.isAfter(LocalDate.now(clock))) {
            messages.addMessage(new MessageBuilder()
                .error()
                .source("visitDate")
                .code("booking.visitDate.notFuture")
                .arg(date.toString())
                .defaultText("The selected date is invalid.")
                .build());
            return false;
        }
        return true;
    }

    public void warnUnavailable(String serviceName, MessageContext messages) {
        messages.addMessage(new MessageBuilder()
            .warning()
            .code("booking.slot.unavailable")
            .arg(serviceName)
            .defaultText("The service is temporarily unavailable.")
            .build());
    }

    public void confirmMessage(String bookingCode, MessageContext messages) {
        messages.addMessage(new MessageBuilder()
            .info()
            .code("booking.confirmed")
            .arg(bookingCode)
            .defaultText("Reservation confirmed.")
            .build());
    }
}
~~~

This illustrative class can be dropped into an application once `Booking` and a `Clock` bean are defined. It uses `date.toString()` to pass an ISO string argument, avoiding the misconception that `MessageFormat` automatically formats every `java.time` type. In production, the validator must also account for the service's time zone, booking rules, and date limits.

Example `Clock` bean:

~~~java
@Bean
Clock bookingClock() {
    return Clock.systemUTC();
}
~~~

If "today" is defined in the Vietnam time zone, replace this with `Clock.system(ZoneId.of("Asia/Ho_Chi_Minh"))` and test with `Clock.fixed(...)`; never let two validation layers use different time zones.

### 11.2. Flow XML Using the Special Variable `messageContext`

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="booking" class="com.example.booking.flow.Booking"/>

    <view-state id="details" view="booking/details" model="booking">
        <binder>
            <binding property="visitDate" required="true"/>
        </binder>
        <transition on="next" to="review">
            <evaluate expression="bookingMessages.validateVisitDate(booking, messageContext)"/>
        </transition>
        <transition on="cancel" to="cancelled" bind="false"/>
    </view-state>

    <view-state id="review" view="booking/review">
        <transition on="back" to="details" bind="false"/>
        <transition on="confirm" to="finished"/>
    </view-state>

    <end-state id="finished" view="booking/finished"/>
    <end-state id="cancelled" view="booking/cancelled"/>
</flow>
~~~

This flow illustrates **navigation and messaging**, not full commit logic. `Booking`, Spring MVC integration, view templates, and validation rules must be supplied by the application. A real booking outcome needs a service checking permissions, slot availability, transactions, and idempotency.

When `validateVisitDate` returns `false`, the transition action prevents the flow from moving to `review`; messages recorded in `messageContext` remain available when re-rendering `details`. Parse errors on `visitDate` can occur before the action runs, in which case the framework emits the corresponding binding message.

### 11.3. Reading Messages by Source

`MessageContext` supports:

~~~java
org.springframework.binding.message.Message[] all =
    messages.getAllMessages();

org.springframework.binding.message.Message[] dateMessages =
    messages.getMessagesBySource("visitDate");

boolean hasErrors = messages.hasErrorMessages();
~~~

`getAllMessages()` serves an overall message list; `getMessagesBySource("visitDate")` displays errors next to a field. Distinguish **field messages** from **global messages** so global errors are not lost when a view only renders field errors.

### 11.4. Resource Bundle in Flow Expressions

Web Flow exposes the EL variable `resourceBundle` to read message resources, for example:

~~~xml
<on-entry>
    <set name="flashScope.reviewTitle"
         value="resourceBundle['booking.review.title']"/>
</on-entry>
~~~

This is a **snippet** inside a state with `<on-entry>`; syntax and variable scope can be verified against your actual expression parser/config. For static copy that must always follow the current locale, prefer resolving codes when rendering the view rather than caching translated strings in `flowScope` long-term.

## 12. Displaying Messages with Spring MVC/Thymeleaf or JSF

Action code writes messages, but users only see them when **the view renders the message section properly**. Check field errors, global warnings, and confirmation notices, especially when the flow re-renders the same state after validation failure.

### 12.1. Static Messages in Thymeleaf

In a Thymeleaf template integrated with Spring MVC, message expressions reference codes:

~~~html
<h1 th:text="#{booking.review.title}">Review reservation</h1>
<label for="visitDate" th:text="#{booking.field.visitDate}">
    Visit date
</label>
~~~

This looks up **view messages** via the locale and message source used by Thymeleaf. It differs from adding message resolvers to Web Flow's `MessageContext`. Both mechanisms should use **the same codes/translations or synchronized resource sets**, without assuming they automatically share the same `MessageSource` instance when an application configures multiple sources.

### 12.2. Flow Field Errors

A Thymeleaf form template using Spring binding:

~~~html
<form method="post" th:action="${flowExecutionUrl}"
      th:object="${booking}">
    <label for="visitDate" th:text="#{booking.field.visitDate}">
        Visit date
    </label>
    <input id="visitDate" type="date" th:field="*{visitDate}">

    <p class="field-error" role="alert"
       th:if="${#fields.hasErrors('visitDate')}"
       th:errors="*{visitDate}">
        Invalid date
    </p>

    <button type="submit" name="_eventId_next">Continue</button>
</form>
~~~

This sample assumes `MvcViewFactoryCreator` and Spring Bean Binding/Thymeleaf are configured to expose field errors through Spring's binding API. **Verify the bridge from Web Flow's `MessageContext` to your actual view**: not every `ViewResolver` configuration automatically propagates all message types into `#fields`.

If you need to render messages directly from `MessageContext`, use `getAllMessages()` or `getMessagesBySource("visitDate")` at the view/adapter layer. CSS/HTML design should distinguish errors, warnings, and info; ensure text is accessible to keyboard users and assistive technologies rather than only changing an input border color.

### 12.3. Displaying in JSF

With Spring Faces/JSF, Web Flow documentation describes the `resourceBundle` EL variable:

~~~xml
<h:outputText value="#{resourceBundle.bookingConfirmed}"/>
~~~

When using JSF, check `FacesMessage`, your component library, `spring-faces`, and the JSF version compatible with your SWF release. Web Flow 3.x targets Spring 6/Jakarta with JSF 4.0+, while Web Flow 4.x requires a newer JSF generation per that branch's reference guide. Do not copy JSP/JSF rendering syntax directly into Thymeleaf without checking the corresponding integration.

### 12.4. Form-Level Error Messages

Beyond field-specific errors like `source("visitDate")`, a flow can emit a general warning or error:

~~~java
messages.addMessage(new MessageBuilder()
    .error()
    .code("common.error.unexpected")
    .defaultText("We could not finish the request. Please try again.")
    .build());
~~~

That message has no `source`, fitting a banner at the top of the form or a general error region. In the UI, you can show an error summary with links to invalid fields. Never hide global messages simply because a view focuses on per-property rendering.

## 13. Locale, Switching Languages Mid-Flow, and Redirects

**Locale** is the language/region context selected for a request. Spring MVC provides `LocaleResolver`/`LocaleContextResolver`, which can rely on `Accept-Language`, cookies, session, or an application-configured policy. Since Spring Web Flow sits atop MVC/Servlet at the web layer, verify that the locale reaches message resolution on every request of an execution.

### 13.1. Three Common Locale Resolution Strategies

| Strategy | Source | Watch out for |
| --- | --- | --- |
| `AcceptHeaderLocaleResolver` | Browser `Accept-Language` header | Does not store an explicit user language selection |
| `CookieLocaleResolver` | Application-set locale cookie | Needs proper cookie policy and HTTPS |
| `SessionLocaleResolver` | HTTP session attribute | Lost on session end; handle on logout |

If using `LocaleChangeInterceptor` with a parameter such as `lang=vi`, choose a resolver **that supports changing the locale** and ensure the interceptor applies to URLs handled by Web Flow; header-only resolvers may not support `setLocale` as expected.

Interface language is not an authorization check. Users can change the `lang` query parameter, but that must never alter identity, draft ownership, or transaction outcomes.

### 13.2. What Happens When a User Switches from Vietnamese to English?

Suppose:

1. The user opens `details` with locale `vi-VN`.
2. Validation emits `booking.visitDate.required`; the view renders Vietnamese.
3. The user switches language to `en-US` and submits the form again.
4. The new request must resolve keys under the chosen locale and display English.

If the application **stored already-translated strings** in `flowScope` during step 1, that string may continue appearing in Vietnamese at step 4. Prefer storing **codes + domain data**, or letting `MessageContext` manage resolvers per Web Flow's semantics, then verify behavior across redirects and locale switches.

SWF docs state that `MessageContext` preserves messages across redirects, but that **does not guarantee every implementation re-translates already-resolved messages on a locale change**. In tests, observe actual behavior and decide whether to refresh, clear, or re-create messages upon a new language request.

### 13.3. Locale Is Not Time Zone

`vi-VN` is a locale, whereas `Asia/Ho_Chi_Minh` is a time zone. A visit date is a `LocalDate`, while a payment timestamp may be an `Instant` or `ZonedDateTime`. If a message includes dynamic dates/times, know whether the value is a calendar date or an absolute instant, and format for both the right locale **and** time zone.

Never use formatted date strings to evaluate business rules; validation must operate on parsed date/time objects. Convert values to user-facing strings only at render time.

### 13.4. Fallback for Confirmation Codes After the Flow Ends

If the user confirms successfully and the execution ends, revisiting the old URL may no longer have a `MessageContext`. Therefore:

- The result page right after the flow can render `booking.confirmed` with the confirmation code.
- For viewing a receipt later, the server loads the booking from the database and **builds the message in the current request's locale**.
- Do not persist raw translated text like "Đã xác nhận..." as long-term business data; store status codes/types and required values.

This also lets users review a past booking in a newly selected language long after the flow finished.

## 14. Designing Fallback Text Responsibly

`defaultText` is helpful, but it should follow **clear usage rules**. The goal is never showing raw technical keys or blank error pages when a translation is missing.

| Message type | What should defaultText do? | Example |
| --- | --- | --- |
| Field validation | Show how to fix input, requiring no technical knowledge | "Please enter a visit date." |
| Sold out / price changed | Explain what changed and the next action | "This service is full, please choose another." |
| Success | State the confirmed outcome without leaking extra data | "Reservation confirmed." |
| System error | General sentence with recovery step | "Unable to complete. Please try again." |
| Permission denied | Do not leak info about other resources | "You do not have permission to perform this action." |

### 14.1. Three Fallback Tiers to Design

1. **Specific translation** for the message/field.
2. **Generic translation** if wording can be safely reused.
3. **Concise default text** without leaking technical details.

That way, when `booking.visitDate.required` is missing, `booking.form.required` can still inform the user before hitting the default sentence.

### 14.2. Do Not Overuse Fallback

If every message has Vietnamese `defaultText`, the English version can silently mix two languages whenever a key is missing. Therefore:

- Add tests or key-diffing tools to catch missing translations.
- Log missing codes for **observability**, never exposing raw keys or stack traces to the UI.
- Define the product's default language clearly and consistently across Boot's global bundle and flow bundles.
- For critical flows like payments, permissions, or legal notices, never treat an overly generic fallback as a substitute for reviewed translations.

Do not use `useCodeAsDefaultMessage=true` as a production UX strategy; that mode is meant for spotting missing keys during development.

## 15. Common Pitfalls and How to Investigate

| Symptom | Common cause | What to check |
| --- | --- | --- |
| UI displays `booking.confirmed` instead of prose | Missing key, message source returns code | Bundles, emitted code, fallback config |
| UI shows `???key???` or lookup error | Missing key/default, view resolver handles missing message | MessageSource and view engine |
| Vietnamese bundle not used | Wrong request locale, misnamed file, source not loaded | `LocaleResolver`, `messages_vi.properties`, classpath |
| Some messages stay English under `vi-VN` | Key missing in vi, falling back to root bundle | Diff keys across both bundles |
| `{0}` appears literally | Message not formatted or no arguments supplied | `MessageBuilder.arg`, pattern, and source |
| Service name and count swapped | Swapped `{0}`/`{1}` in translation | Argument contract and tests |
| Single quote missing/corrupted | `MessageFormat` interprets `'` | Escape quotes, `alwaysUseMessageFormat` |
| Date field error ignores specific key | Model short name/property mismatch | Actual `typeMismatch` codes emitted |
| Language changed but old message stays Vietnamese | String cached in scope or message snapshot | Per-request locale and resolution timing |
| Form errored with no visible message | View does not render `MessageContext`/`BindingResult` | View adapter, field source, HTML output |
| Success message shown when transaction failed | Message emitted too early | Emit success only after confirmed commit |
| Error duplicates repeatedly on Back | Message added multiple times without lifecycle cleanup | Message creation site, `messageContext` lifecycle |
| Garbled Vietnamese accents | Encoding mismatch across file/bundle/runtime | UTF-8, Spring message source encoding |
| Error message leaks secret code | Sensitive data passed to arguments/logs | Data handling policy, output encoding |

### 15.1. Systematic Troubleshooting Steps

For **raw keys appearing in UI**:

1. Record the exact code emitted by the action/validator and the request's locale.
2. Verify the bundle file is packaged on the classpath next to the flow XML or under the global basename.
3. Confirm there are no case, dot, prefix, or model short-name typos in the key.
4. Check which message source the view/flow actually uses and its fallback hierarchy.
5. Call `MessageSource.getMessage` directly in a unit test with the same code/args/locale.
6. Inspect rendered HTML if the unit test resolves fine while the UI remains wrong.

For **right code but wrong arguments**, focus on `arg`/`resolvableArg`, `{0}`/`{1}` ordering, `MessageFormat`, and locale. For **missing field errors**, inspect `source` and view integration before editing properties files.

## 16. Minimal Test Suite for Codes, Arguments, and Fallbacks

### 16.1. Unit Testing Spring MessageSource Across Two Locales

JUnit Jupiter example with `ResourceBundleMessageSource`, assuming the files from section 7 live under `src/main/resources/flows/booking/`:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.Locale;
import org.junit.jupiter.api.Test;
import org.springframework.context.NoSuchMessageException;
import org.springframework.context.support.ResourceBundleMessageSource;

class BookingMessagesTest {
    private ResourceBundleMessageSource source() {
        ResourceBundleMessageSource source = new ResourceBundleMessageSource();
        source.setBasename("flows/booking/messages");
        source.setDefaultEncoding("UTF-8");
        source.setFallbackToSystemLocale(false);
        return source;
    }

    @Test
    void vietnameseBundleUsesArgument() {
        String text = source().getMessage(
            "booking.remaining", new Object[] {2},
            Locale.forLanguageTag("vi-VN"));

        assertEquals("Chỉ còn 2 chỗ.", text);
    }

    @Test
    void englishUsesDefaultBundle() {
        String text = source().getMessage(
            "booking.confirmed", new Object[] {"BK-001"}, Locale.US);

        assertEquals("Reservation BK-001 was confirmed.", text);
    }

    @Test
    void unknownCodeCanHaveExplicitFallback() {
        String text = source().getMessage(
            "booking.future.key", null,
            "Message is being updated.",
            Locale.forLanguageTag("vi-VN"));

        assertEquals("Message is being updated.", text);
    }

    @Test
    void unknownCodeWithoutFallbackIsAnError() {
        assertThrows(NoSuchMessageException.class, () ->
            source().getMessage("booking.unknown", null, Locale.US));
    }
}
~~~

The English test uses the default bundle because `messages_en.properties` was optional in the example; if you create an `en` file with that key, verify the actual content from that source. These unit tests prove **Spring `MessageSource`** resolves codes and formats arguments; they **do not by themselves prove Web Flow is wired to the right message source**.

### 16.2. Testing MessageBuilder and MessageContext Directly

Create a `DefaultMessageContext` with the prepared `MessageSource`; record a resolver with:

~~~java
MessageContext messages = new DefaultMessageContext(source);

messages.addMessage(new MessageBuilder()
    .error()
    .source("visitDate")
    .code("booking.visitDate.required")
    .defaultText("Please enter a visit date.")
    .build());

assertTrue(messages.hasErrorMessages());
assertEquals(1, messages.getMessagesBySource("visitDate").length);
~~~

This snippet assumes imports for `MessageContext`, `DefaultMessageContext`, `MessageBuilder`, and a `MessageSource` variable `source`. When you need to verify **resolved text** by locale, use the locale context/test infrastructure of your SWF version rather than counting messages and assuming translation succeeded.

### 16.3. Integration Tests by State and Locale

| ID | Context | Action | Expectation |
| --- | --- | --- | --- |
| M01 | `vi-VN`, missing `visitDate` | Event `next` | Stay on form, display Vietnamese sentence |
| M02 | `en-US`, missing `visitDate` | Event `next` | Same code, English sentence |
| M03 | `vi-VN`, invalid date type | POST `visitDate=abc` | Field-specific `typeMismatch` message |
| M04 | Specific key missing, generic key present | Record message via `codes` | Displays generic text with resolved field name |
| M05 | Both keys missing | Record message with `defaultText` | Fallback sentence displayed |
| M06 | No key and no fallback | Test lookup | Clear error detected, not silently ignored |
| M07 | Two arguments | Test `booking.capacity.limit` | Guest count and service name in right positions |
| M08 | `resolvableArg` | Use `booking.field.visitDate` | Field name translated, not raw code |
| M09 | Message with apostrophe | Resolve `It''s...` pattern | Apostrophe and arguments preserved |
| M10 | State transition with redirect | Record error/notice and render | Message reaches target view per flow |
| M11 | Back after validation error | Return to view | Old messages do not duplicate endlessly |
| M12 | Switch locale mid-execution | `vi-VN` then `en-US` | Content follows new locale policy |
| M13 | Two separate flows in one session | Trigger error in flow A | Flow B does not receive A's messages |
| M14 | Flow timeout | Submit stale execution URL | Does not leak another user's messages/data |
| M15 | Validation fails | Click `confirm` | Business action does not commit |
| M16 | Service reports sold out | Emit `booking.slot.unavailable` | Warning with step to re-select |
| M17 | Commit succeeds | Emit `booking.confirmed` after commit | Correct booking code, no false success |
| M18 | Encoding check on Vietnamese diacritics | Test UTF-8 resources | No garbled encoding characters |
| M19 | Field error + global banner together | Render view | Both field errors and global messages appear |
| M20 | Revisit receipt after flow ends | Authorized GET receipt | Generates content from DB in current locale |

### 16.4. Separating Test Layers

**Unit tests** check codes/arguments/defaultText and per-locale bundles. **Flow tests** verify validator actions emit messages, preserve state, and survive redirects. **MVC integration tests** verify `LocaleResolver`, view resolvers, HTML output, and binding errors. **Service tests** ensure success is emitted only after transaction commit, while business errors return proper codes and leave no partial writes.

Do not treat a code resolving in a unit test as proof the UI will display correctly when `MessageContext` uses a different message source.

## 17. Exercises and Solutions

### Exercise A — Choosing `arg` vs. `resolvableArg`

Given messages:

~~~properties
booking.form.required=The {0} field is required.
booking.field.visitDate=visit date
~~~

**Task:** Write a `MessageBuilder` using the generic key to display "The visit date field is required."

**Suggested answer:**

~~~java
new MessageBuilder()
    .error()
    .source("visitDate")
    .code("booking.form.required")
    .resolvableArg("booking.field.visitDate")
    .defaultText("Please enter a visit date.")
    .build();
~~~

If you replace `resolvableArg` with `arg` using the same string, the output may contain the literal `booking.field.visitDate` instead of the translated field name.

### Exercise B — Designing Generic and Specific Codes

A form has `visitDate`, `email`, and `numberOfGuests`. Define message codes for missing-value errors on each field, one generic code, Vietnamese/English translations, and fallback text. For guest count less than 1, use a dedicated validation code rather than `typeMismatch` because the integer still parses.

**Acceptance criteria:** clear code list, argument contracts when `{0}` is used, exact field sources, ordered fallback, and tests for both locales.

### Exercise C — Missing Vietnamese Translation

`booking.slot.unavailable` exists in `messages.properties` but is absent from `messages_vi.properties`. The request locale is `vi-VN`.

**Answer:** the system may pull the sentence from the English root bundle, depending on the message source hierarchy and lookup order. Write a test proving actual behavior, then add the Vietnamese translation; never assume "it will definitely show English" without verifying configuration.

### Exercise D — Switching Languages Mid-Flow

A user on `details` enters an invalid date and sees a Vietnamese error; then switches language to English and clicks `next` again.

**Task:** explain why storing **codes and data** is better than storing already-translated sentences in `flowScope`; write tests for requests before and after switching locales. Distinguish messages already resolved in an execution snapshot from newly generated messages in a fresh request.

### Exercise E — Finding Bugs in Properties

~~~properties
booking.confirmed=It's confirmed: {0}
booking.capacity.limit=Registered {1} guests for {0}.
~~~

**Task:** check the single quote `'` under `MessageFormat`, verify `{0}`/`{1}` ordering against the Java call site, and add unit tests to observe actual output. Do not substitute values via manual string concatenation in a controller.

## 18. Production Readiness Checklist for Message Codes

- [ ] Every business error has a **stable, language-independent code**.
- [ ] Codes are named by feature and semantics, avoiding a single generic `error` for every case.
- [ ] `source` on field errors matches the model/binder property path.
- [ ] `info`/`warning`/`error` levels match impact and user remediation.
- [ ] `codes` are ordered from specific to generic; `defaultText` is understandable.
- [ ] A default `messages.properties` exists alongside bundles for all supported locales.
- [ ] Precedence between Spring Boot global messages and flow-specific messages is clearly tested.
- [ ] Every `{0}`/`{1}` placeholder has an argument contract and parse/format tests.
- [ ] Field names are translated via `resolvableArg` when using generic messages.
- [ ] `MessageFormat` is tested with quotes, numbers, locales, and date/time formatting.
- [ ] `typeMismatch` errors use keys matching the actual model short name and property.
- [ ] Views render both field errors and global messages.
- [ ] Redirects, back navigation, locale changes, and session expiration do not corrupt content.
- [ ] Translated strings are not persisted as long-term business data if locale switching is needed.
- [ ] No raw codes, stack traces, secrets, or excessive personal data appear in UI/logs.
- [ ] Success messages are emitted only after business state is confirmed.
- [ ] Automated tests detect missing keys and regressions across Vietnamese/English bundles.

## 19. Official References

1. [Spring Web Flow 3.x Reference — Working with Messages](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/) — section **13.12**, covering `MessageContext`, plain/internationalized messages, flow bundles, and `typeMismatch` keys.
2. [Spring Web Flow — MessageBuilder Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/message/MessageBuilder.html) — `code`, `codes`, `arg`, `resolvableArg`, `defaultText`, `source`, and severities.
3. [Spring Web Flow — MessageContext Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/binding/message/MessageContext.html) — managing and querying messages in a flow.
4. [Spring Framework — MessageSource API](https://docs.spring.io/spring-framework/docs/6.1.x/javadoc-api/org/springframework/context/MessageSource.html) — resolving codes, arguments, locales, default messages, and `NoSuchMessageException`.
5. [Spring Framework — ApplicationContext internationalization](https://docs.spring.io/spring-framework/reference/core/beans/context-introduction.html) — `MessageSource`, `ResourceBundleMessageSource`, and parent contexts.
6. [Spring Boot — Internationalization](https://docs.spring.io/spring-boot/reference/features/internationalization.html) — configuring `spring.messages.basename`, root bundles, and fallbacks.
7. [Spring MVC — Locale](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-servlet/localeresolver.html) — `LocaleResolver`, `LocaleChangeInterceptor`, and time zone info.
8. [Java SE — MessageFormat](https://docs.oracle.com/en/java/javase/17/docs/api/java.base/java/text/MessageFormat.html) — `{0}` syntax, number/date formatting, and quoting rules.

**Key takeaway:** In Spring Web Flow, application logic records **message codes and arguments**, `MessageSource` selects **locale translations**, and `defaultText` supplies **fallback text** when lookup fails. Design the progression specific key → generic key → fallback, test both bundles and real UI rendering, and keep business messages consistent with states, validation, redirects, and transaction outcomes.
