# Required Fields at the Binding Level in Spring Web Flow

In **Spring Web Flow** (`SPRING_WEB_FLOW`), a `view-state` typically displays a form for the user to enter or edit a model. When they click **Continue**, values from the HTTP request are bound to the corresponding Java properties. Some fields must have data before the process is allowed to proceed—such as recipient name, email, or check-in date.

The **`required="true"`** attribute on the `<binding>` element lets you declare a model property as required at **Web Flow's binding layer**. If the submitted value is empty, Web Flow generates a binding/validation error and re-renders the view so the user can fix it. This mechanism ensures the server validates data during postback processing, even when the user bypasses browser-side checks.

This lesson in the **Form Binding** chapter explains how to declare required fields, how they interact with the model, conversion, and validation, how to skip binding on Cancel, and how to test and handle errors in a multi-step journey.

## 1. What Does Required at the Binding Level Mean?

Suppose a delivery registration form has three properties:

| Model property | Requirement | Reason |
| --- | --- | --- |
| `recipientName` | Required | Must know the recipient |
| `deliveryAddress` | Required | Need an address for delivery |
| `deliveryNote` | Optional | User may leave blank |

When defining the `view-state`, declare required properties explicitly:

```xml
<view-state id="enterDelivery" model="delivery">
    <binder>
        <binding property="recipientName" required="true" />
        <binding property="deliveryAddress" required="true" />
        <binding property="deliveryNote" />
    </binder>

    <transition on="continue" to="reviewDelivery" />
</view-state>
```

`required="true"` instructs Web Flow to check the binding's value when the form is submitted. If a required binding receives an empty value, binding produces an error and the current view is re-rendered for the user to correct. The `continue` transition is not executed as a valid form submission.

This is a **server-side binding** rule. It is neither merely a red asterisk in the UI nor a Java property on the model. Web Flow uses the binder configuration to know which fields must have values when receiving data from the view.

## 2. Distinguishing Web Flow `required` from HTML `required`

Two attributes share the same name but execute in different places:

| Mechanism | Declaration | Who enforces it? | Can it be bypassed? |
| --- | --- | --- | --- |
| Web Flow `required` | `<binding property="recipientName" required="true" />` | Server, during binding | Client cannot disable the server rule by editing HTML |
| HTML `required` | `<input name="recipientName" required>` | Browser | Can be disabled or bypassed by sending a manual request |
| Business validation | Validator or service checking the model | Server | Must not be replaced by UI checks |

Both can be combined:

- HTML `required` lets the browser guide the user before submitting the form.
- Web Flow `required="true"` ensures the server still checks the value when processing the request.
- Business validators check more complex rules, such as whether the address is in a delivery zone or the pickup date is not in the past.

**Never treat HTML `required` as data protection.** Users can submit requests via DevTools, curl, or another HTTP client without browser HTML validation. Critical required rules must be verified on the server.

## 3. Declaring Required Bindings in Flow XML

Booking flow example:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd"
      start-state="enterBooking">

    <var name="booking"
         class="com.example.booking.BookingForm" />

    <view-state id="enterBooking"
                view="booking/details"
                model="booking">
        <binder>
            <binding property="guestName" required="true" />
            <binding property="email" required="true" />
            <binding property="checkInDate" required="true" />
            <binding property="specialRequest" />
        </binder>

        <transition on="continue" to="reviewBooking" />
        <transition on="cancel"
                    to="bookingCancelled"
                    bind="false" />
    </view-state>

    <view-state id="reviewBooking" view="booking/review">
        <transition on="back" to="enterBooking" />
        <transition on="confirm" to="bookingConfirmed" />
    </view-state>

    <end-state id="bookingConfirmed" />
    <end-state id="bookingCancelled" />
</flow>
```

Reading the configuration piece by piece:

- `<var>` creates the `booking` model for the flow to use.
- `model="booking"` points to the object receiving data from the view-state.
- `<binder>` lists the properties allowed to bind on this view.
- `guestName`, `email`, and `checkInDate` have `required="true"` so they must have values.
- `specialRequest` does not enable required, so it is optional under the binder configuration.
- The `cancel` transition has `bind="false"` to skip model binding and validation when the user cancels.

If no `<binder>` is declared, eligible public properties of the model may by default become candidates for receiving request data. Declaring a binder explicitly both marks required fields and restricts the set of bindable properties for the view.

## 4. Form Submitting Data to the Model

With JSP and Spring form tags, the `booking/details` view can be written as:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="booking">

    <label for="guestName">Guest Name</label>
    <form:input path="guestName" id="guestName" required="required" />
    <form:errors path="guestName" cssClass="error" />

    <label for="email">Email</label>
    <form:input path="email" id="email" type="email" required="required" />
    <form:errors path="email" cssClass="error" />

    <label for="checkInDate">Check-in Date</label>
    <form:input path="checkInDate" id="checkInDate" />
    <form:errors path="checkInDate" cssClass="error" />

    <label for="specialRequest">Special Request</label>
    <form:textarea path="specialRequest" id="specialRequest" />

    <button type="submit" name="_eventId_continue" value="1">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel" value="1">
        Cancel
    </button>
</form:form>
```

Points to note:

1. `modelAttribute="booking"` must refer to the model declared by the `view-state`.
2. `path="guestName"`, `path="email"`, and `path="checkInDate"` must match the JavaBean properties.
3. `action="${flowExecutionUrl}"` uses the URL to resume the current flow, carrying the proper execution key.
4. `_eventId_continue` and `_eventId_cancel` signal events to Web Flow.
5. `form:errors` displays binding/validation errors for the corresponding field.
6. HTML `required` is added for better UX, while the server still enforces checks via the XML binder.

With Thymeleaf or JSF, view syntax differs, yet the principles stay identical: input names must match properties, requests must resume the right flow execution, and the server must apply configured binding/validation.

## 5. What Happens When a Required Field Is Left Blank?

Suppose the user sends the request:

```text
POST /booking?execution=e1s1

guestName=
email=guest@example.test
checkInDate=2026-12-12
_eventId_continue=1
```

Here `guestName` is empty. The processing can be depicted as:

```mermaid
sequenceDiagram
    participant B as Browser
    participant W as Spring Web Flow
    participant M as Booking model
    B->>W: POST form + event continue
    W->>W: Restore flow execution
    W->>M: Bind guestName, email, checkInDate
    W->>W: Check required bindings
    W-->>B: Re-render booking/details with guestName error
    Note over W,B: Transition continue is not executed
```

Expected outcome:

- The model receives valid values that the binder can assign.
- Binding `guestName` raises an error because the submitted value is empty.
- Web Flow keeps the user on the current view and displays the error.
- The user enters their name again and resubmits the `continue` event.
- Only when binding and related validation succeed can the event drive the transition to `reviewBooking`.

When binding fails, do not assume every property was updated or that no property was updated. Design your form and business logic so no side effects execute merely because part of the model received data.

## 6. Required Binding Checks Presence, Not Validation

`required="true"` focuses on whether the bound value is empty. It does not replace format checks or business rules.

| Submitted value | Required binding | Additional checks that may be needed |
| --- | --- | --- |
| `guestName=""` | Rejected as empty | Display required-name message |
| `guestName="An"` | Present | May check length or allowed characters |
| `guestName="   "` | Check application trim/validator rules | Use `NotBlank`-style validation or normalize whitespace |
| `email="abc"` | Present so required may pass | Validate email format |
| `checkInDate="not-a-date"` | Data present but conversion may fail | Configure date converter/formatter |
| `packageCount="0"` | Value present, non-empty | Validate count must be greater than 0 |
| `packageCount="-2"` | Value present and convertible to number | Validate positive value |
| `specialRequest=""` | Valid if field is optional | Enforce max length if needed |

For whitespace-only strings, do not assume `required` automatically trims whitespace. If domain rules treat blank strings as empty, normalize input or use an appropriate validator, such as a `NotBlank` constraint when compatible Bean Validation is configured.

Similarly, the number `0` is a present value. If `packageCount` must be greater than 0, use numeric validation or business rules; do not rely on `required` to express that constraint.

### Binding, Conversion, and Validation Are Three Distinct Steps

- **Binding:** mapping request fields onto model properties.
- **Conversion:** converting string values to Java types, e.g., `"12"` to `Integer`.
- **Validation:** verifying bound values satisfy data/business rules.

For instance, `email="abc"` binds cleanly to `String` and passes `required` because it is non-empty, yet fails email format validation. Conversely, `packageCount="abc"` can fail conversion before business validation even runs.

## 7. Scope of `required` per `view-state`

Required bindings are declared inside a `view-state`'s binder. This means each screen can enforce a different set of required fields.

Example of an order flow:

| View-state | Required fields | Optional fields |
| --- | --- | --- |
| `customerDetails` | `fullName`, `email` | `companyName` |
| `deliveryDetails` | `address`, `city`, `postalCode` | `deliveryNote` |
| `paymentDetails` | `paymentMethod`, `billingAddress` | `promotionCode` |
| `reviewOrder` | Accepts no form edits | Displays data only for confirmation |

Do not mark every field of the entire wizard as required in every `view-state`. When the user is on the address step, they cannot supply `paymentMethod` yet; the binder on the address step should check only the properties belonging to that step.

Example:

```xml
<view-state id="customerDetails"
            view="order/customer"
            model="orderForm">
    <binder>
        <binding property="fullName" required="true" />
        <binding property="email" required="true" />
        <binding property="companyName" />
    </binder>
    <transition on="continue" to="deliveryDetails" />
</view-state>

<view-state id="deliveryDetails"
            view="order/delivery"
            model="orderForm">
    <binder>
        <binding property="address" required="true" />
        <binding property="city" required="true" />
        <binding property="postalCode" required="true" />
        <binding property="deliveryNote" />
    </binder>
    <transition on="continue" to="paymentDetails" />
    <transition on="back" to="customerDetails" />
</view-state>
```

Each state sets the input contract for its screen. When navigating back to a prior state, verify previously entered data persists according to scope/model and that new bindings do not unexpectedly wipe out earlier values.

## 8. Cancel Button and `bind="false"`

A form with required fields must still let users exit before completing every field. If the `cancel` event also forced binding/validation, users could be unable to cancel because the form is empty.

Spring Web Flow allows disabling binding on a transition:

```xml
<view-state id="enterBooking"
            view="booking/details"
            model="booking">
    <binder>
        <binding property="guestName" required="true" />
        <binding property="email" required="true" />
    </binder>

    <transition on="continue" to="reviewBooking" />
    <transition on="cancel"
                to="bookingCancelled"
                bind="false" />
</view-state>
```

With `bind="false"`, Web Flow skips model binding and validation for that Cancel event. Users can leave the view without making the form valid.

Apply this only to events genuinely entitled to bypass data. Never set `bind="false"` on order confirmation or payment events if those events rely on the newly entered data.

If you want a **Back** button to bypass validation, decide based on UX and data-preservation needs. When binding is skipped, unsubmitted edits on the current screen may not be written to the model; do not promise users that every character just typed will be preserved.

## 9. Required Binding and Restricting Bindable Properties

Declaring `<binder>` does more than mark required fields. It also defines the exact set of properties the view is allowed to update.

Suppose a model contains both user-editable fields and server-managed fields:

```java
public class BookingForm {
    private String guestName;
    private String email;

    private Long accountId;
    private Boolean paid;
    private BigDecimal totalPrice;

    // Getters/setters
}
```

Bind only the fields the user is permitted to edit:

```xml
<binder>
    <binding property="guestName" required="true" />
    <binding property="email" required="true" />
</binder>
```

Do not include `accountId`, `paid`, or `totalPrice` in the form's binder. Without a restrictive binder, many public model properties can qualify to receive request parameters, creating a **mass assignment** risk depending on domain and user roles.

`required` applies only to properties with declared bindings. It is not an allowlist and does not by itself stop clients from sending extra fields. **Allowlisting and `required` solve two different problems:**

- Allowlist: which fields are permitted to be updated?
- Required: must a bound field have a value?

Beyond the binder, the backend must still verify booking ownership, pricing, and payment status. Never rely on hidden inputs or execution keys as proof of authorization.

## 10. How Are Errors Displayed to Users?

When a required binding fails, Web Flow records errors in its binding/message context and re-renders the view. With JSP and Spring form tags, errors can be shown next to each field:

```jsp
<form:form modelAttribute="booking"
           method="post"
           action="${flowExecutionUrl}">
    <form:input path="guestName" />
    <form:errors path="guestName" cssClass="error" />

    <form:input path="email" />
    <form:errors path="email" cssClass="error" />

    <button type="submit" name="_eventId_continue" value="1">
        Continue
    </button>
</form:form>
```

Messages can be customized via your application's message codes/bundles. Use clear wording indicating which field needs attention, such as:

- "Please enter the recipient name."
- "Please enter the delivery address."
- "Please select a check-in date."

Never expose technical messages like converter class names or stack traces to end users. Server logs may record error details for diagnostics, while avoiding unnecessary logging of personal data.

If the view does not display errors, check that the model attribute name matches, the view renders the right error tags/messages, and the request posts back to the active flow execution.

## 11. Testing Required Fields

Test through real requests or flow execution tests, not merely by inspecting HTML for a `required` attribute.

| Scenario | Request | Expected outcome |
| --- | --- | --- |
| All required fields supplied | Valid name, email, date | Binding succeeds and transition runs |
| Missing name | Empty `guestName` | Required error raised; stays on view |
| Missing email | `email` has no value | Required error raised; stays on view |
| Missing parameter | Request omits `guestName` | Required binding reports error |
| Optional field empty | Empty `specialRequest` | No required error for this field |
| Whitespace string | `guestName="   "` | Verify trim/validator per app policy |
| Invalid email format | `email="abc"` | Required may pass; format validator must fail |
| Number equals 0 | `packageCount=0` | Required may pass; positive-number validator must handle |
| Cancel empty form | `cancel` event with `bind="false"` | Reaches Cancelled state without running binding/validation |
| Field outside allowlist | `paid=true` | Field is not updated from request |
| Back then continue | Enter data, go back, resubmit | Data retained as designed and required applies to current view |

A test should verify at least:

1. The active state prior to submission.
2. The event and request parameters sent.
3. Model values after binding.
4. Mapping/validation errors when required fields are empty.
5. State after the request—not just HTTP status.
6. Data is not persisted to the database while the form is invalid.

### Checking with DevTools

Open browser **Network** tools and inspect the request:

- Does the request URL contain the current execution key?
- Does the form submit the right field names?
- Is an empty required field actually sent with an empty value, or omitted because it was `disabled`?
- Is `_eventId_continue` or the matching event correct?
- Does the response re-render the view or redirect to the next state?

When a request omits a field, verify the binder sees the missing value and produces a required error per configuration. Avoid relying solely on visually inspecting the input box on screen.

## 12. Common Mistakes and Fixes

| Symptom | Cause to check | How to fix |
| --- | --- | --- |
| Empty field still transitions | Binding lacks `required`, or view does not use expected model | Check `model`, `binder`, property names, and request |
| Required field always errors even when filled | Input name differs from property, field omitted, or converter fails | Compare `path`/`name`, setters, and conversion errors |
| Cancel fails on empty form | Cancel transition still runs binding/validation | Use `bind="false"` on Cancel transition |
| Returning to screen loses data | Incorrect model/scope or binding behavior in prior state | Inspect scope and actual request on Back |
| HTML blocks it, manual request gets through | Only HTML `required` attribute was set | Declare `required="true"` in Web Flow |
| Whitespace-only string accepted | `required` checks binding emptiness, not trim/NotBlank | Normalize input or add validator |
| Zero passes `required` | Numeric value is present, not empty | Add min/positive validation |
| Sensitive field modified | Binder does not restrict properties | Declare binder allowlist, use form DTO |
| Errors missing on JSP | View does not render errors or wrong model name | Check `form:errors`, message context, and model |

To dig deeper into errors, temporarily enable Web Flow logging:

```properties
logging.level.org.springframework.webflow=DEBUG
logging.level.org.springframework.binding=DEBUG
```

Exact loggers and verbosity vary by version. When investigating, cross-check flow ID, state ID, event, property names, and mapping/validation errors. Never log full form payloads or personal data into shared logs.

## 13. Practice Exercise: Required Fields on an Address Step

An order flow has model `delivery`:

```java
public class DeliveryForm {
    private String recipientName;
    private String address;
    private String deliveryNote;

    // Getters/setters for the three properties
}
```

`view-state` definition:

```xml
<view-state id="enterDelivery"
            view="order/delivery"
            model="delivery">
    <binder>
        <binding property="recipientName" required="true" />
        <binding property="address" required="true" />
        <binding property="deliveryNote" />
    </binder>

    <transition on="continue" to="reviewOrder" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

The user sends these requests:

**Request A:**

```text
recipientName=Lan
address=12+Le+Loi
deliveryNote=
_eventId_continue=1
```

**Request B:**

```text
recipientName=
address=12+Le+Loi
deliveryNote=Call before delivery
_eventId_continue=1
```

**Request C:**

```text
recipientName=
address=
deliveryNote=
_eventId_cancel=1
```

**Questions:**

1. Does Request A pass required binding? Why?
2. Which property errors on Request B, and how does the flow respond?
3. Is Request C blocked by required binding?
4. If Request B sends `recipientName="   "`, what kind of check should be added if domain rules reject whitespace-only names?
5. If the client adds `paid=true`, how do you prevent that property from being updated?

**Solution hints:**

- Request A provides both required values; `deliveryNote` is optional. If conversion and other validations pass, `continue` can transition to `reviewOrder`.
- Request B lacks `recipientName`; binding raises a required error and `order/delivery` re-renders. The `continue` transition does not complete.
- Request C sends the `cancel` event. Because the transition has `bind="false"`, binding/validation are skipped for Cancel and the flow goes to `cancelled`.
- `required` does not replace trim/NotBlank rules; add normalization or an appropriate validator.
- The binder declares only `recipientName`, `address`, and `deliveryNote`, so `paid` is outside the bindable property set. The backend must still retain full control over payment status.

## 14. Pre-Production Form Checklist

- [ ] `view-state` declares the right `model`.
- [ ] Binder explicitly lists properties allowed to receive input.
- [ ] Truly mandatory fields have `required="true"`.
- [ ] Optional fields are not accidentally marked required.
- [ ] Input names match properties and have valid setters/access paths.
- [ ] Converters fit each field's data type.
- [ ] Validators check formats, whitespace, and business rules.
- [ ] Error messages render beside fields or in a summary error area.
- [ ] Cancel event has a clear binding/validation policy.
- [ ] Requests submit to the current flow execution URL with the active execution key.
- [ ] Sensitive fields are excluded from the binder and protected by the backend.
- [ ] Tested empty data, missing parameters, wrong types, Back, and Cancel.

**Key takeaway:** `required="true"` on `<binding>` is a binding-layer enforcement rule in Spring Web Flow. It checks incoming data on view postback, raises errors, and keeps the user on the screen when a required field is empty. Combining a binder allowlist, conversion, validation, and `bind="false"` on Cancel makes multi-step forms both usable and protective of your server-side data contract.

## References

- [Spring Web Flow 2.5.1 — Rendering Views, Specifying Bindings Explicitly](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/views.html)
- [Spring Web Flow 2.4.x — Rendering Views](https://docs.spring.io/spring-webflow/docs/2.4.x/reference/htmlsingle/)
- [BinderConfiguration.Binding API — required binding](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/engine/builder/BinderConfiguration.Binding.html)

Check the documentation for the exact Spring Web Flow version you are using before applying to a project, especially when the binder, conversion service, or view technology has been customized.
