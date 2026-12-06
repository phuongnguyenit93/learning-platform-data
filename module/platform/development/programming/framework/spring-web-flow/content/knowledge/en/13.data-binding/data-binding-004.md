# Handling missing inputs and unconvertible values in Spring Web Flow

In a multi-step form, errors are not only "the user typed something wrong." A request can **omit a required field**, submit an **empty string** for a required field, or submit a **value that cannot be converted into a Java type**. These three cases look similar in the UI, yet they have different causes, detection points, and fixes.

This lesson belongs to the **Data Binding** chapter of the **SPRING_WEB_FLOW** module. Spring Web Flow models web journeys using **states, events, transitions, and subflows**, preserves data across screens using scopes, and integrates with Spring MVC to perform **form binding, validation**, and recovery when users enter invalid data or send malformed requests. The goal is to design a flow that reports errors accurately, preserves valid inputs, and does not advance states while data remains invalid.

## 1. How does input flow from HTTP into the model?

Suppose a user places an order in three steps:

1. **contact**: full name and email.
2. **quantity**: quantity and requested delivery date.
3. **review**: review details, go back to edit, then confirm.

At the `quantity` step, the form submits:

```http
POST /orders/new?execution=<execution-key>
Content-Type: application/x-www-form-urlencoded

_eventId_next=&itemCount=3&requestedDate=2027-01-15
```

SWF uses the event name `next` to locate a transition and uses the view-state's binder to populate form fields into the model object. Conceptual path:

```mermaid
flowchart TD
    A["HTTP request\nparameters + event"] --> B{"Does event need binding?"}
    B -->|"No: back/cancel"| N["Transition per configuration"]
    B -->|"Yes"| C["Find bindable properties"]
    C --> D{"Value present in request?"}
    D -->|"Missing binder-required field"| E["Binding message"]
    D -->|"Present"| F["Convert String to Java type"]
    F -->|"Failed"| E
    F -->|"Succeeded"| G["Update form model"]
    G --> H["State validation"]
    H -->|"Violation"| I["Validation message"]
    H -->|"Valid"| J["Transition to target state"]
    E --> K["Stay on view and display errors"]
    I --> K
```

**Three layers must be distinguished:**

- **Binding** determines which fields are allowed to be updated, reads request data, and maps it to the corresponding property.
- **Conversion** is part of binding: values from the request (usually strings) must be converted into `Integer`, `LocalDate`, `BigDecimal`, `enum`, or another type.
- **Validation** verifies that converted values satisfy constraints such as "minimum quantity is 1", "requested date must be in the future", or "email cannot be blank".

A request can pass conversion yet fail validation. For example, `itemCount=-2` converts cleanly into an integer, but violates a positive-quantity rule.

## 2. Classifying scenarios: missing, empty, invalid

This table helps avoid showing one generic error message for every failure:

| HTTP data | Condition | Example | What to check |
|---|---|---|---|
| Parameter absent | **Missing** | Request has no `itemCount` | Does the binder require the parameter to be present? |
| Parameter present but empty | **Empty** | `itemCount=` | Does the converter treat empty as null or fail? Does validation require a value? |
| Whitespace only | **Blank** | `fullName=%20%20` | Is trimming/normalization and `@NotBlank` applied? |
| Wrong format | **Conversion failure** | `itemCount=abc` | Converter cannot produce an `Integer` |
| Out of type range | **Conversion failure** | Number too large for `Integer` | Converter or type bounds reject it |
| Convertible but violates rule | **Validation failure** | `itemCount=0` | `@Min(1)` or business validator |
| Property not allowed to bind | **Disallowed input** | Request injects `approved=true` | Binder whitelist and authorization checks |
| Parameter absent because HTML omits it | **Expected omission** | Unchecked checkbox | Define clear default values and handling |

In particular, **missing** differs from **empty**:

```text
# itemCount field not sent at all
_eventId_next=

# Field sent, but value is an empty string
_eventId_next=&itemCount=

# Field sent with a value that cannot be parsed as a number
_eventId_next=&itemCount=abc
```

You cannot tell which case a request falls into from a form screenshot alone. When diagnosing, inspect the **actual request parameters** using a network inspector or HTTP test, while avoiding logging sensitive data.

## 3. Creating a JavaBean used across the flow

A simple model for the order example:

```java
package com.example.orders;

import java.io.Serializable;
import java.time.LocalDate;

public class OrderDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String fullName;
    private String email;
    private Integer itemCount;
    private LocalDate requestedDate;

    public OrderDraft() {
    }

    public String getFullName() { return fullName; }
    public void setFullName(String fullName) {
        this.fullName = fullName;
    }

    public String getEmail() { return email; }
    public void setEmail(String email) {
        this.email = email;
    }

    public Integer getItemCount() { return itemCount; }
    public void setItemCount(Integer itemCount) {
        this.itemCount = itemCount;
    }

    public LocalDate getRequestedDate() { return requestedDate; }
    public void setRequestedDate(LocalDate requestedDate) {
        this.requestedDate = requestedDate;
    }
}
```

**Why choose `Integer` over `int`?** Because `Integer` can be `null`, clearly representing "quantity not yet provided." With `int`, the default is `0`, making it easy to confuse "the user hasn't entered anything" with "the user intentionally entered 0." Choosing a wrapper type does not handle errors automatically: you still need binding and validation.

**For `LocalDate`**, parsing date strings depends on the conversion service and the application's format/locale settings. Do not assume every version of Spring Web Flow automatically understands an arbitrary date format such as `15/01/2027`. Define formats and conversions according to your active stack.

This object is a **draft for a flow execution**; it should not hold Spring services, connections, or sensitive business entities. When restoring an execution from snapshots or sessions, the model must also be compatible with the repository's state-storage mechanism.

## 4. Configuring a binder whitelist and required fields

Example XML configuration at the flow level:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft" class="com.example.orders.OrderDraft"/>

    <view-state id="contact"
                view="orders/contact"
                model="draft">
        <binder>
            <binding property="fullName" required="true"/>
            <binding property="email" required="true"/>
        </binder>

        <transition on="next" to="quantity"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="quantity"
                view="orders/quantity"
                model="draft">
        <binder>
            <binding property="itemCount" required="true"/>
            <binding property="requestedDate" required="true"/>
        </binder>

        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review"
                view="orders/review"
                model="draft">
        <transition on="back" to="quantity"
                    bind="false" validate="false"/>
        <transition on="confirm" to="complete"
                    bind="false" validate="false"/>
    </view-state>

    <end-state id="complete" view="orders/complete"/>
    <end-state id="cancelled" view="orders/cancelled"/>
</flow>
```

From this configuration:

- When the user is at `contact`, the binder only accepts `fullName` and `email`.
- At `quantity`, the binder only accepts `itemCount` and `requestedDate`.
- `required="true"` marks **required binding**: the field must have an input value when the request runs binding per configuration; missing-field errors are handled at the binding layer.
- Events `back` and `cancel` set `bind="false" validate="false"` so the user can leave a step even if the form is incomplete.
- `model="draft"` points to the existing object in the flow, rather than creating a new draft on every request.

**Important limitation:** `required="true"` on a binder **does not replace** content constraints. For instance, `fullName=` sends the parameter yet is still an empty string; you need `@NotBlank` or equivalent validation logic. For numeric fields, an empty string may become `null` or trigger a conversion error depending on the converter. Afterward, `@NotNull` and `@Min` are still needed if the business requires a valid positive count.

At the same time, **a binder whitelist is not the sole security measure**. The service must still verify authorization, business values, and up-to-date data before saving.

## 5. Handling missing inputs: don't treat every omitted field as an error

HTTP forms follow browser rules: not every input visible on screen always appears in the request.

### 5.1. When an input is truly required

If the user clicks `next` and the request omits `itemCount` while the binder declares `required="true"`, the application must remain in the current state and report the error via SWF's binding mechanism.

Example:

```text
_eventId_next=&requestedDate=2027-01-15
# itemCount does not appear at all
```

In this situation, check whether the **frontend sent the exact field name**. A typo like `itemsCount` (with an extra `s`) prevents the binder from matching property `itemCount`, even though the user typed a number.

### 5.2. When a field may be omitted intentionally

For example, a checkbox:

```html
<label>
  <input type="checkbox" name="giftWrap" value="true">
  Gift wrap
</label>
```

Per standard HTML form behavior, an unchecked checkbox **does not send** the `giftWrap` parameter. If the binder treats every missing `giftWrap` as an error, leaving gift wrap unchecked becomes impossible.

Design approaches:

1. Allow optional fields to be omitted and define an explicit default value.
2. Use the framework's checkbox/field-marker support or a **properly configured** hidden input to represent the unchecked state.
3. When a form supports multiple actions, distinguish "save draft" from "continue" so not all fields are required simultaneously.
4. Never rely on checkboxes to represent privileges: every flag with business impact must be verified on the server.

**Note:** `<input disabled>` is not submitted with an HTML form. If a field must be displayed yet still submitted, explicitly design where that data comes from; hidden inputs can also be tampered with, so they cannot be a trusted source for privileges, prices, or user identity.

### 5.3. A missing parameter does not always mean clearing the old value

In a multi-step flow, `draft` might already hold `itemCount=3` from a previous request. If the current request does not re-send `itemCount`, whether to retain the old value or report it as missing depends on the **binding configuration**, business requirements, and current event.

A dangerous mistake is interpreting "field absent from request" as "the user wants to clear the field" and blindly setting every property to `null`. Never do this automatically for all requests, especially partial AJAX submits and `back` events. Distinguish clearly:

- **Parameter absent**: check the binding policy and event.
- **Empty parameter present**: the user/HTML actually submitted an empty value.
- **Explicit clear command**: the application may need a dedicated event or field marker with explicit semantics.

### 5.4. Conditionally required fields

Suppose `deliveryMode=DELIVERY` requires an address, whereas `PICKUP` does not. Do not put `required="true"` on `address.street` unconditionally across all cases and steps. Instead:

- Let the binder allow the property on the appropriate view.
- Have the validator check the relationship between `deliveryMode` and the address.
- If the address is missing under `DELIVERY`, attach an error to `address.street`.
- Under `PICKUP`, do not complain about an unused address field being absent.

**Binding requirements** and **business requirements** are two separate layers; conditional cross-field rules generally belong in validation.

## 6. When conversion fails: from String to Java type

Values submitted through HTML forms usually arrive at the server as strings. The converter attempts to turn them into the JavaBean property's type.

Example with `Integer itemCount`:

| Input | Common conversion outcome | Next check |
|---|---|---|
| `3` | `Integer.valueOf(3)` | Check `@Min(1)` if configured |
| `0` | Converts to integer `0` | Validation may reject it |
| `-5` | Converts to integer `-5` | Validation may reject it |
| `abc` | Cannot convert to `Integer` | Binding/conversion error |
| `3.5` | Usually invalid for an integer | Binding/conversion error |
| Very long string | May exceed type bounds | Binding/conversion error |
| Empty string | Depends on converter: `null` or error | Handle `@NotNull`/messages explicitly |

Example failing request:

```http
POST /orders/new?execution=<execution-key>
Content-Type: application/x-www-form-urlencoded

_eventId_next=&itemCount=three&requestedDate=2027-01-15
```

The failure on `itemCount` is not because `@Min(1)` failed: **the quantity was never converted to `Integer`** so that constraint could be evaluated on the submitted value. SWF should keep the user on the current view and provide a binding message, rather than proceeding with the old or default value.

### 6.1. Never swallow errors and default to 0

An incorrect approach:

```java
int count;
try {
    count = Integer.parseInt(requestValue);
} catch (NumberFormatException ex) {
    count = 0; // Hides the root cause
}
```

Then a user who typed `three` sees "quantity must be greater than 0" or gets `0` saved, even though the original error was a **format error**. A better approach is to let the binder/conversion service report the failure clearly and not treat the submitted data as valid.

A converter may normalize valid input, but it should never turn an unparseable value into an arbitrary "valid" result just to mask an error.

### 6.2. When conversion fails, what value does the model hold?

If `draft.itemCount` was previously `3` and the user then submits `itemCount=abc`, you cannot conclude from `draft.itemCount` still holding `3` that the new request succeeded. The binder may leave the previous model value intact while recording a type conversion error.

What to verify in tests:

- The `next` event **does not transition to the next state**.
- A binding error is recorded against property `itemCount`.
- The UI informs the user that the submitted input could not be converted.
- The input field displays the appropriate value supported by view binding so the user can fix it without accidentally losing valid fields.
- The service has not been called to persist any transaction.

Never use the old model value as proof that the new input was valid.

## 7. Conversion service, date formats, and locale

`Integer` is straightforward; dates, decimals, and enums have many formatting choices.

### 7.1. `LocalDate` requires consistent formatting rules

Suppose a user types:

```text
requestedDate=15/01/2027
```

while the conversion service only accepts ISO format:

```text
requestedDate=2027-01-15
```

Then a date that is completely valid in business terms fails **due to a format mismatch**. Clearly define which format the UI accepts and configure the matching converter/formatter for your SWF version.

Do not assume Spring MVC's `@DateTimeFormat` is automatically applied in every Spring Web Flow setup. SWF has its own binding/conversion system and integrates with Spring's `ConversionService` depending on version and configuration. Test with the exact form and converter used by the flow.

### 7.2. Decimals and separators

Depending on locale, users may type:

```text
1,5
1.5
1.000,50
1,000.50
```

Not every string means the same thing across locales. Use `BigDecimal` for monetary amounts, apply converters/formatters aligned with application policy, and validate value ranges. Never use `double` and manually parse currency by stripping all commas and dots.

**Prices, order totals, and discounts** must be computed or verified by the backend; successful conversion from a hidden field does not prove the value is trustworthy.

### 7.3. Enums and unknown values

Suppose a model has `DeliveryMode { PICKUP, DELIVERY }`. A request with `deliveryMode=UNKNOWN` may fail to convert to the enum. This is a binding error, distinct from a valid enum value that the current user is not permitted to select.

When designing the UI, submit **stable machine codes** (`PICKUP`, `DELIVERY`) and localize display labels. Do not use a localized label like `"Nhận tại quầy"` directly as the enum code unless the backend has an explicit converter for it.

### 7.4. When a custom converter is needed

When a domain type is `ProductCode`, `TimeSlotId`, or a composite code, you may need a custom converter/formatter. Rules:

1. A converter only parses syntax/values into the target type.
2. Invalid values must be reported as unconvertible; never silently substitute a default.
3. Validators/services further verify whether the code exists, belongs to the user, or is still available.
4. Register the converter in the **conversion service actually used by SWF's binder**, not only in a standalone bean that the flow never references.
5. Test valid, empty, invalid, and locale-specific inputs.

## 8. Keeping the journey intact when binding or validation fails

Not all transitions need to handle binding the same way:

| Event | Meaning | Typically appropriate configuration |
|---|---|---|
| `next` | Complete the step and move forward | Enable binding and validation |
| `back` | Return to edit the previous step | Often `bind="false" validate="false"` |
| `cancel` | Cancel the entire journey | Usually skip binding/validation |
| `saveDraft` | Save an incomplete draft | Needs an explicit contract: which fields may be omitted? |
| `confirm` | Final business commit | Must validate all data and permissions, even if view binding is off |

If the user is on `quantity` with `itemCount=abc` and clicks `back`, it makes no sense to force them to fix the numeric field before returning to the contact screen. That is why disabling binding and validation on purely navigational events is appropriate.

Conversely, clicking `next` must run full checks so a malformed draft never reaches `review`. When binding errors occur, keep the same flow execution and re-render the current view with messages; do not start a new flow just to show errors.

### 8.1. Multiple submit buttons and event names

A JSP using Spring MVC form tags might look like this:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form id="quantityForm"
           method="post"
           action="${flowExecutionUrl}"
           modelAttribute="draft">

    <label for="itemCount">Quantity</label>
    <form:input id="itemCount" path="itemCount"/>
    <form:errors path="itemCount"
                 cssClass="field-error"/>

    <label for="requestedDate">Requested date</label>
    <form:input id="requestedDate" path="requestedDate"/>
    <form:errors path="requestedDate"
                 cssClass="field-error"/>

    <button type="submit" name="_eventId_back">Back</button>
    <button type="submit" name="_eventId_next">Continue</button>
</form:form>
```

Here the form action must be the **execution URL provided by SWF**. The name `_eventId_next` or `_eventId_back` determines which event fires per the view integration convention. If the HTML sends the wrong event name or uses a stale execution key, that is an **HTTP navigation** issue and should not be mistaken for a converter bug.

**Integration note:** `<form:errors>` only renders properly when SWF errors are bridged to the view mechanism that Spring MVC form tags read. Test integration with the actual renderer; not every template engine reads `MessageContext` automatically.

### 8.2. Why is input not preserved after an error?

Several common mistakes:

- A controller or action creates `new OrderDraft()` on every view re-render.
- The form points to a new execution instead of resuming the current one.
- The UI reads directly from the converted model instead of the binding result / rejected value supported by the renderer.
- Errors lack a property path so they do not appear next to the input.
- A primitive `int` is used on the model, turning "not entered" into `0`.

Fix the root cause across **model lifecycle, binding mechanism, and view integration**, rather than patching visible symptoms with a line of JavaScript.

## 9. Displaying errors on the right field and in the right language

Spring Web Flow provides messaging tools such as `MessageContext`, `MessageBuilder`, and binding/validation errors so views can respond to the user.

A field-level message needs three parts:

1. **Error source**: property path, e.g., `itemCount` or `address.city`.
2. **Error category**: binding/conversion, required, validation, or business rule.
3. **Guidance text**: clear wording, optionally resolved via `MessageSource` by `Locale`.

Suggested message table:

| Error | Helpful message | Where to display |
|---|---|---|
| `itemCount` omitted when required | "Please enter a quantity." | Next to quantity field |
| `itemCount=abc` | "Quantity must be a whole number." | Next to quantity field |
| `itemCount=0` | "Quantity must be at least 1." | Next to quantity field |
| `requestedDate` invalid format | "Requested date must follow a supported date format." | Next to date field |
| Order save service unavailable | "Unable to save order right now. Please try again." | Page-level banner |
| Session expired | "Your input session has expired. Please start again." | General message page/block |

If adding a message manually from a validator, you can use:

```java
messageContext.addMessage(
    new MessageBuilder()
        .error()
        .source("itemCount")
        .code("orders.itemCount.min")
        .defaultText("Quantity must be at least 1.")
        .build()
);
```

This snippet **illustrates a validation message**, not advice to catch `NumberFormatException` in every controller and build messages manually. Binder conversion errors should be handled by the binding infrastructure and presented consistently in the view. If you need to customize conversion messages, use the message codes/resolvers compatible with your project's SWF version and binder.

### 9.1. Message codes and fallback

Example bundles:

```properties
# messages_vi.properties
orders.itemCount.required=Vui lòng nhập số lượng.
orders.itemCount.invalidNumber=Số lượng phải là số nguyên.
orders.itemCount.min=Số lượng phải từ 1 trở lên.
orders.requestedDate.invalid=Ngày nhận chưa đúng định dạng.
```

```properties
# messages_en.properties
orders.itemCount.required=Please enter a quantity.
orders.itemCount.invalidNumber=Quantity must be an integer.
orders.itemCount.min=Quantity must be at least 1.
orders.requestedDate.invalid=Please enter a valid date.
```

`orders.itemCount.invalidNumber` is an **application-defined code**; it does not mean SWF's default binder automatically emits that exact code. For default binding errors, inspect the actual codes/message sources emitted by your SWF version and configure resolution accordingly.

### 9.2. Accessibility

- Place error messages next to clearly labeled inputs.
- Link invalid inputs to their error description elements using `aria-describedby`.
- Set `aria-invalid="true"` when an error is present and clear it once fixed.
- Do not rely on red color alone; include clear instructional text.
- For multiple errors, consider a summary at the top of the form without excessive duplication.
- Never expose tokens, internal technical details, or sensitive data in messages.

## 10. Validation after binding succeeds

Annotations on the JavaBean can define **post-conversion** rules:

```java
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public class OrderDraft {
    @NotBlank
    private String fullName;

    @NotBlank
    @Email
    private String email;

    @NotNull
    @Min(1)
    private Integer itemCount;

    // Other fields, getters, and setters ...
}
```

The example uses `jakarta.validation.*`, matching a Spring/Jakarta stack. Older versions may require `javax.validation.*`; do not mix the two incompatible APIs.

**Notes on each annotation:**

- `@NotBlank`: ensures the string has non-whitespace content.
- `@NotNull`: ensures the object is non-null, suitable for `Integer` fields.
- `@Min(1)`: checks that the converted number is at least 1.
- `@Email`: checks email syntax per the provider; does not verify that the mailbox exists.

**Important:** SWF **does not automatically run all Bean Validation annotations** merely because they exist on the model. Validation must be configured or invoked through a compatible model/validator mechanism for the appropriate view-state or action. When a flow has multiple steps, use **state-specific validation or validation groups** so `contact` is not blocked by `quantity`'s `itemCount`.

At the final step, the business service must still re-validate the entire draft and permissions, even after the user has passed every screen. Request data can be tampered with or backend state can change after an earlier validation step.

## 11. Nested data and collections: fields can be missing at many levels

If the model expands to:

```text
OrderDraft
├── contact.email
├── delivery.address.city
└── lines[0].quantity
```

the binder receives matching property paths when the form is submitted, for example:

```text
contact.email=lan@example.test
delivery.address.city=Hanoi
lines[0].quantity=two
```

Failure cases:

- `contact.email` is not sent: check required binding for the view and validation.
- `delivery.address` is `null`: the binder cannot traverse to `city` if the object graph is uninitialized or lacks appropriate auto-grow support.
- `lines[0].quantity=two`: conversion fails on a nested property.
- Client submits `lines[999999].quantity=5`: can cause resource/binding issues if the list size is unbounded.

For multi-step models, proactively initialize required child objects, use per-step binder whitelists, bound collection sizes, and verify error property paths. **The error path must match the field name** in the view, such as `lines[0].quantity`, so the message renders next to the right input box.

Avoid using complex JPA entities directly as form models if they contain fields or associations users must not modify.

## 12. When an error is not a binding error

Many errors look like "cannot continue" yet have nothing to do with conversion.

| Symptom | How to recognize | Diagnostic direction |
|---|---|---|
| Flow launch GET returns 404 | Never enters a view-state | Flow ID, `FlowHandlerMapping`, registry, URL |
| POST with stale execution key | Flow cannot resume the execution | Session, action URL, execution repository |
| POST returns 403 | Request blocked by Security/CSRF | Token, permissions, filter chain |
| POST stays on state with field errors | Binding or validation from view-state | Request parameters, conversion, messages |
| POST stays on state without field errors | Wrong event, guard, or navigation logic | Submit button name, transitions, logging |
| POST enters review but save fails | Business or transaction error | Service, latest data, recovery branch |
| 500 while rendering view | Template missing or view error | View resolver, model, JSP/Thymeleaf |

Avoid tweaking `FlowHandlerMapping` just because `itemCount=abc` failed to convert; once the request enters the flow, diagnose inside binder/conversion. Conversely, if the URL is unmapped, changing `@Min` will not make the flow launch.

## 13. Testing against a missing/empty/invalid/valid matrix

A meaningful test suite should **distinguish input categories** instead of having only "valid" and "invalid" buckets.

| ID | Input at quantity step | Expectation |
|---|---|---|
| B01 | Omit `itemCount`, required binding enabled | Stay on `quantity`, report missing field |
| B02 | Send `itemCount=` | Stay on view, report empty/invalid per configured converter and validation |
| B03 | `itemCount=abc` | Conversion error on `itemCount`, no state transition |
| B04 | `itemCount=999999999999999999999` | Fails `Integer` conversion |
| B05 | `itemCount=0` | Conversion succeeds, `@Min(1)` rejects |
| B06 | `itemCount=3`, valid date | Transitions to `review` |
| B07 | Date `15/01/2027`, only ISO accepted | Date conversion error with clear message |
| B08 | `back` while `itemCount=abc` | Returns to `contact` if event disables binding/validation |
| B09 | `cancel` with all fields missing | Ends flow per configuration, not blocked by binding |
| B10 | Extra `approved=true` sent | Unlisted field is not updated |
| B11 | Optional checkbox omitted | No unintended required error |
| B12 | Two requests from two executions | Drafts stay isolated even in the same session |
| B13 | Resubmit form with expired key | Controlled expiration handling, does not silently create a new draft |
| B14 | Confirm when data is no longer valid in service | Service rejects safely without corrupt writes |
| B15 | Nested error `lines[0].quantity=abc` | Error has exact path, does not bleed onto other items |

### 13.1. Flow execution test

SWF provides test helpers such as `AbstractXmlFlowExecutionTests` (depending on version). A flow-engine test can:

1. Start the flow and assert state `quantity` after the contact step.
2. Create a `MockExternalContext` with request parameter `itemCount=abc`.
3. Signal the `next` event through the test harness with that external context.
4. Assert the state remains `quantity` and a binding message exists for `itemCount`.
5. Replace with `itemCount=3` and a valid date, then assert the transition.

**Do not directly set `draft.itemCount = 3` and conclude form binding passes.** A test that mutates the model directly only proves states/transitions can read the model, not that HTTP inputs convert properly.

### 13.2. HTTP integration test

With `MockMvc` or an equivalent servlet environment:

```java
// Illustrative test structure, not a standalone runnable class.
// Application context must include matching MVC + SWF + view + security setup.

MvcResult start = mvc.perform(get("/orders/new"))
        .andReturn();

// Test helpers extract the form action/execution URL and session
// from the application's actual response.
String action = extractFormAction(start);
MockHttpSession session = sessionOf(start);

MvcResult invalid = mvc.perform(
        post(action)
            .session(session)
            .with(csrf())
            .param("_eventId_next", "")
            .param("itemCount", "abc")
            .param("requestedDate", "2027-01-15"))
        .andReturn();

// Follow redirect/forward if any; verify the view remains on
// quantity and the error is attached to itemCount, not just HTTP status.
```

Here `extractFormAction` and `sessionOf` are **helpers you must implement** for your real views/templates; `.with(csrf())` applies only when the application uses Spring Security Test with CSRF enabled. The flow execution URL must be extracted from the response, not hardcoded as `execution=e1s1`.

With JSP, `MockMvc` may only simulate a forward without rendering JSP to full HTML; if you need to assert messages rendered on the actual page, use a real servlet integration or browser test environment.

### 13.3. Asserting both messages and preserved data

Every invalid-input test should assert:

- **State**: remains on the view to fix.
- **Message**: error has the right source, e.g., `itemCount`, and appropriate text or message code.
- **Model**: previously entered valid fields remain intact and are not reset.
- **Transition**: persistence action does not run while data is invalid.
- **HTTP**: at integration level, the form execution URL and session are used properly.

That way tests reflect real user experience rather than merely checking "an exception happened."

## 14. Practice exercise: appointment booking form

Build a three-step flow:

```text
contact → schedule → review → completed
```

Model `AppointmentDraft`:

```java
private String email;
private Integer participants;
private LocalDate appointmentDate;
private Boolean online;
```

Requirements:

1. In `contact`, only allow binding `email`; validate that email is non-blank and validly formatted.
2. In `schedule`, allow binding `participants` and `appointmentDate`; use `required="true"` for fields that must always be submitted on event `next`.
3. `participants` must be an integer from 1 to 20. Test inputs: missing parameter, empty string, `abc`, `0`, `21`, `3`.
4. Pick a date format and configure a compatible converter/formatter; also test an unsupported format.
5. Add `online` as a checkbox; intentionally handle the unchecked case where HTTP omits the parameter.
6. Events `back` and `cancel` must not be blocked by validation on blank fields.
7. When a conversion error occurs, stay on `schedule`, preserve `email`, and do not call the save service.
8. Use field messages with exact property paths; provide Vietnamese and English message bundles.
9. Use a binder whitelist so requests from `schedule` cannot modify a field like `approvalStatus`.
10. Re-validate data, slot availability, and permissions when `review` confirms; handle duplicate requests safely.

**Self-check:**

**1. Are `itemCount=` and omitting the `itemCount` parameter identical?** No. One submits an empty value while the other is completely absent; required binding and converters/validators may handle them differently.

**2. Why is `itemCount=0` usually a validation error rather than a conversion error?** Because `0` converts to `Integer` cleanly, yet violates `@Min(1)`.

**3. If a checkbox is unchecked, is the missing parameter an error?** Not necessarily. That is normal HTML behavior; the application must define a default value, field marker, or appropriate binding strategy.

**4. Why is `@NotNull` still needed even when `required="true"` is declared?** Because required binding enforces input presence during binding, whereas validation verifies the Java property holds a valid value; the two mechanisms do not replace each other.

**5. What should happen when clicking `back` while a numeric input is invalid?** If `back` is configured with `bind="false" validate="false"`, the user returns to the previous state without being blocked by that input error.

**6. If a test calls `signalEvent("next")` on a model populated via setters, has it tested conversion?** No. You must pass request parameters through binding or run HTTP integration tests.

## 15. Pre-release checklist for multi-step forms

- [ ] Distinguished **missing**, **empty**, **blank**, **invalid format**, and **out-of-range** inputs.
- [ ] `<binder>` allows only the fields needed by each view-state.
- [ ] `required="true"` is used only where field presence is truly required during binding.
- [ ] Wrapper types (`Integer`, `Boolean`, ...) are used when representing an unset state.
- [ ] Content constraints (`@NotBlank`, `@NotNull`, `@Min`, ...) are applied at the right time.
- [ ] Conversion service/formatters match Java types and UI formats/locales.
- [ ] Invalid inputs are never silently converted to 0, a default date, or an arbitrary enum.
- [ ] Binding/conversion errors keep the user on the right view with clear messages.
- [ ] Error `source` paths match form property names, including nested objects.
- [ ] `back`/`cancel` events are not blocked by unnecessary binding/validation.
- [ ] Checkboxes, disabled fields, and partial submits are handled intentionally.
- [ ] Drafts and valid fields are preserved when re-rendering after errors.
- [ ] Sensitive fields and business rules are re-checked in the service before saving.
- [ ] Flow tests and HTTP tests cover missing, empty, wrong-type, valid, and expired-execution cases.

**Remember:** **Missing input** belongs to the request/binder contract; **unconvertible input** belongs to conversion; and **a converted value that breaks a rule** belongs to validation. Separating these three layers cleanly, attaching messages to exact properties, and preserving the flow execution on errors make multi-step Spring Web Flow journeys reliable and easy to troubleshoot.
