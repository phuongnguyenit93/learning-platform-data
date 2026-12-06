# Matching HTML Field Names to Model Structure

In the **SPRING_WEB_FLOW** module, form binding maps user-submitted data into a `view-state`'s model. For binding to work properly, HTML field names must describe exact property paths within the Java object used by the `view-state`. A field may bind to a flat property, a nested property, or a collection element. When field names mismatch the model structure, data may fail to update, binding errors may occur, or users may submit fields the application never intended to expose for modification.

This lesson focuses on aligning HTML `name` attributes with JavaBean models, using Spring form tags, configuring bindable field allowlists, handling type conversion and validation, and running the checks needed for multi-step forms to operate safely.

## 1. Core Rule: `name` Maps to a Property Path

Browsers submit name/value pairs for submitted controls. In plain HTML, the `name` attribute serves as the key for each submitted value. The `id` attribute mainly serves CSS, JavaScript, and `<label>` association; it does not determine which model property gets updated.

For example, if the model has an `email` property, the submitted input needs `name="email"`:

```html
<label for="email">Email</label>
<input id="email" name="email" type="email">
```

If the field has `id="email"` yet `name="contactEmail"`, the binder searches for property `contactEmail`. Matching `id` to the property name will not help binding if `name` differs. Conversely, `id` can be `customer-email` while `name` is `customer.email`.

In Spring Web Flow, a `view-state` declares the model the view uses. Example:

```xml
<view-state id="editBooking" view="booking/edit" model="booking">
    <transition on="submit" to="reviewBooking" bind="true" validate="true" />
</view-state>
```

Here `booking` is the model attribute exposed to the view. When the `submit` transition executes binding, Web Flow uses submitted field names to update corresponding properties on the model. Therefore, check three parts together: the `view-state` model, the JavaBean structure, and HTML field names.

## 2. Preparing a JavaBean Model Aligned with the Form

Spring binding relies on property paths and JavaBean property accessors. Bindable properties normally need matching getters and setters, with data types convertible from form strings. Create a form model/DTO representing only the inputs users are allowed to supply.

Example booking form with customer details, item lines, arrival date, and gift-wrap option:

```java
import java.time.LocalDate;
import java.util.ArrayList;
import java.util.List;

public class BookingForm {
    private CustomerForm customer = new CustomerForm();
    private List<BookingItemForm> items = new ArrayList<>();
    private LocalDate arrivalDate;
    private boolean giftWrap;
    private String note;

    public CustomerForm getCustomer() {
        return customer;
    }

    public void setCustomer(CustomerForm customer) {
        this.customer = customer;
    }

    public List<BookingItemForm> getItems() {
        return items;
    }

    public void setItems(List<BookingItemForm> items) {
        this.items = items;
    }

    public LocalDate getArrivalDate() {
        return arrivalDate;
    }

    public void setArrivalDate(LocalDate arrivalDate) {
        this.arrivalDate = arrivalDate;
    }

    public boolean isGiftWrap() {
        return giftWrap;
    }

    public void setGiftWrap(boolean giftWrap) {
        this.giftWrap = giftWrap;
    }

    public String getNote() {
        return note;
    }

    public void setNote(String note) {
        this.note = note;
    }
}

public class CustomerForm {
    private String name;
    private String email;

    public String getName() { return name; }
    public void setName(String name) { this.name = name; }
    public String getEmail() { return email; }
    public void setEmail(String email) { this.email = email; }
}

public class BookingItemForm {
    private String productCode;
    private Integer quantity;

    public String getProductCode() { return productCode; }
    public void setProductCode(String productCode) { this.productCode = productCode; }
    public Integer getQuantity() { return quantity; }
    public void setQuantity(Integer quantity) { this.quantity = quantity; }
}
```

In a real project, each `public` class belongs in its own Java file. Nested properties like `customer` should be initialized before binding or handled by a binder configured for nested auto-growth. For collections, initialize the list and permit only the indices the form actually displays; do not rely on the binder auto-growing lists in every scenario.

Create or load the model before entering the `view-state`, for instance from an action/service:

```xml
<action-state id="prepareBookingForm">
    <evaluate expression="bookingFormService.createForm(flowScope.bookingId)"
              result="flowScope.booking" />
    <transition on="success" to="editBooking" />
</action-state>

<view-state id="editBooking" view="booking/edit" model="booking">
    <transition on="submit" to="reviewBooking" bind="true" validate="true" />
</view-state>
```

The model may be populated from existing data or freshly created. Ensure its structure matches the fields rendered by the view before the user submits the form.

## 3. Matching Field Names to Flat and Nested Properties

For flat properties, the field name equals the property name. For nested properties, use dots to traverse each object level.

| Java model structure | HTML field name (`name`) | Meaning |
|---|---|---|
| `BookingForm.note` | `note` | Booking note |
| `BookingForm.arrivalDate` | `arrivalDate` | Arrival date |
| `BookingForm.customer.name` | `customer.name` | Customer name |
| `BookingForm.customer.email` | `customer.email` | Customer email |
| `BookingForm.items[0].quantity` | `items[0].quantity` | Quantity on the first line item |

Plain HTML can be written as:

```html
<label for="customer-name">Customer Name</label>
<input id="customer-name" name="customer.name" type="text">

<label for="customer-email">Email</label>
<input id="customer-email" name="customer.email" type="email">

<label for="arrival-date">Arrival Date</label>
<input id="arrival-date" name="arrivalDate" type="date">

<label for="booking-note">Note</label>
<textarea id="booking-note" name="note"></textarea>
```

With the nested path `customer.email`, the binder starts from `BookingForm.getCustomer()` and calls `CustomerForm.setEmail(...)`. If `customer` is `null`, the binder cannot proceed unless nested-path auto-growth is enabled and the property type can be instantiated. Pre-initializing child objects in the form model is usually more predictable.

## 4. Using Spring Form Tags to Avoid Name Mismatches

In JSP, Spring form tags generate the `name` attribute from `path`. This avoids duplicating the same property path in multiple places:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post" modelAttribute="booking">
    <label for="customer-name">Customer Name</label>
    <form:input id="customer-name" path="customer.name" />
    <form:errors path="customer.name" cssClass="field-error" />

    <label for="customer-email">Email</label>
    <form:input id="customer-email" path="customer.email" type="email" />
    <form:errors path="customer.email" cssClass="field-error" />

    <label for="arrival-date">Arrival Date</label>
    <form:input id="arrival-date" path="arrivalDate" type="date" />
    <form:errors path="arrivalDate" cssClass="field-error" />

    <button type="submit" name="_eventId_submit" value="true">Continue</button>
</form:form>
```

`modelAttribute="booking"` links the form tag to the view's model attribute. `path="customer.email"` is the property path; the Spring form tag generates the matching `name`. `id` remains a separate HTML attribute. When using plain HTML or another template engine, ensure `name` matches the property path yourself.

In this example, the submit button fires the `submit` event per Spring Web Flow's event ID convention. The event name must match `on="submit"` in a transition. Inspect rendered HTML in the browser to verify that generated input `name` attributes and event names match expectations.

## 5. Matching Collections and Indexed Elements

For a `List` or array, property paths use square-bracket indices. For example, if the model has `List<BookingItemForm> items`, the first row's quantity input is named `items[0].quantity`:

```html
<label for="item-0-code">Product Code</label>
<input id="item-0-code" name="items[0].productCode" type="text">

<label for="item-0-quantity">Quantity</label>
<input id="item-0-quantity" name="items[0].quantity" type="number" min="1">

<label for="item-1-code">Row 2 Product Code</label>
<input id="item-1-code" name="items[1].productCode" type="text">
```

Indices in field names must correspond to element positions in the collection at binding time. If the view renders `items[1]` while the model only has one element, binding may fail or depend on auto-grow settings and collection bounds on the binder. For lists supporting dynamic add/remove, design row creation, enforce element caps, and validate indices before processing.

For maps, property paths can use keys inside square brackets, though keys containing special characters must be escaped/quoted according to the binder's property accessor syntax. If map keys are user-controlled, validate keys and enforce an allowlist. For typical business forms, DTOs with explicit properties are easier to maintain and control than arbitrary maps.

## 6. Choosing Exact Properties Allowed to Bind

Without field restrictions, a request can send extra property names absent from the UI. Never treat hiding fields or omitting them from HTML as a model protection measure. Use `<binder>` inside `view-state` to list properties permitted for binding:

```xml
<view-state id="editBooking" view="booking/edit" model="booking">
    <binder>
        <binding property="customer.name" />
        <binding property="customer.email" />
        <binding property="arrivalDate" />
        <binding property="giftWrap" />
        <binding property="note" />
        <binding property="items[0].productCode" />
        <binding property="items[0].quantity" />
    </binder>
    <transition on="submit" to="reviewBooking" bind="true" validate="true" />
</view-state>
```

When a binder allowlist is declared, only listed properties receive bindings under that configuration. Add property paths for every field that genuinely needs updating and verify the binder handles all collection indices rendered by the view. When using variable-length lists, enforce limits and test the corresponding permitted paths.

Never directly bind sensitive or server-determined fields such as `totalPrice`, `discountApproved`, `ownerId`, `paymentStatus`, `role`, or `approved`. Recalculate prices and verify permissions in services using trusted data. An `<input type="hidden">` is still browser-submitted, and users can alter its value.

## 7. Data Types and Value Conversion

Form values are generally submitted as strings. The binder must convert those strings into each property's Java type. Common cases:

| Java type | Example `name` | Example submitted value | Notes |
|---|---|---|---|
| `String` | `customer.name` | `Nguyen An` | Check length and normalize if needed |
| `Integer` | `items[0].quantity` | `2` | Reject non-numeric strings and check bounds |
| `BigDecimal` | `deposit` | `1250000.00` | Use consistent numeric formatting; never use `double` for money |
| `LocalDate` | `arrivalDate` | `2026-12-05` | Configure formatter/converter matching form format |
| `Enum` | `paymentMethod` | `BANK_TRANSFER` | Accept only allowed enum values |
| `Boolean` | `giftWrap` | `true` | Remember unchecked checkboxes typically omit the field |

For instance, `<input type="date">` normally sends dates in ISO `yyyy-MM-dd` format. If the model uses `LocalDate`, configure `ConversionService` or formatters matching your Spring version and Web Flow setup. For money, use `BigDecimal` with a clearly defined locale-aware format; do not parse currency strings with ad-hoc comma/dot replacements scattered across controllers.

When conversion fails, the binder records a binding error instead of updating the property with an arbitrary value. The view should render the error right beside the corresponding field so the user knows what to fix.

## 8. Checkboxes, Selects, and Fields That May Not Be Submitted

Unchecked HTML checkboxes are normally omitted from the request by the browser. Consequently, the model may fail to receive `false` if the property was previously `true`. In JSP, use `<form:checkbox path="giftWrap" />` so Spring form tags generate checkbox marker support. With plain HTML, handle markers/default values per your application's binder mechanics and test unchecking explicitly.

For selects, option `value` attributes must convert cleanly to the property type:

```jsp
<form:select path="paymentMethod">
    <form:option value="">-- Select method --</form:option>
    <form:option value="CARD">Card</form:option>
    <form:option value="BANK_TRANSFER">Bank Transfer</form:option>
</form:select>
<form:errors path="paymentMethod" cssClass="field-error" />
```

If the property is a `PaymentMethod` enum, `CARD` and `BANK_TRANSFER` must convert cleanly. Never rely on display labels like "Card" for conversion if the enum uses different names. Use converters/formatters with clear rules and test invalid values.

## 9. Binding and Validation Are Related Yet Distinct Steps

Binding moves request data into the model; validation checks whether bound data satisfies rules. In Spring Web Flow, a transition can enable both:

```xml
<transition on="submit" to="reviewBooking" bind="true" validate="true" />
```

When binding or validation produces errors, the flow keeps the user on the `view-state` to show errors and let them edit input. For instance, `items[0].quantity` may successfully bind `"0"` to an `Integer`, yet business validation must still reject quantities under 1. Conversely, `"abc"` cannot convert to `Integer`, making it a binding/type-conversion error before quantity rules are evaluated.

Java validator example:

```java
import org.springframework.validation.Errors;
import org.springframework.validation.Validator;

public class BookingFormValidator implements Validator {

    @Override
    public boolean supports(Class<?> type) {
        return BookingForm.class.isAssignableFrom(type);
    }

    @Override
    public void validate(Object target, Errors errors) {
        BookingForm form = (BookingForm) target;

        if (form.getCustomer() == null ||
                form.getCustomer().getName() == null ||
                form.getCustomer().getName().isBlank()) {
            errors.rejectValue("customer.name", "customer.name.required",
                    "Please enter the customer name.");
        }

        if (form.getItems() == null || form.getItems().isEmpty()) {
            errors.reject("booking.items.required", "Booking requires at least one line item.");
        }
    }
}
```

Register the validator according to your flow/application validation configuration. In the view, display errors by exact property path—such as `customer.name`, `items[0].quantity`, or global form errors. Validation messages do not replace service-level permission and business checks prior to saving data.

## 10. Common Matching Mistakes

| Mistake | Symptom | How to check and fix |
|---|---|---|
| Right `id` but wrong `name` | Model property never changes | Inspect request payload and align `name` to property path |
| Using label text instead of property name | Binder cannot find property | Use JavaBean property name, e.g., `customer.email` |
| Missing getter/setter or type mismatch | Binding error or no update | Check JavaBean accessors and converters |
| Child object is `null` | Cannot bind `customer.name` | Initialize nested object or configure nested auto-growth |
| Collection index out of bounds | Binding error or skipped line | Sync indices with model, cap size, and validate inputs |
| Unchecked checkbox omits value | Old value lingers in model | Use Spring form checkbox or explicit marker handling |
| Sensitive UI-absent field still binds | Forged request alters property | Use binder allowlist and form DTO containing only permitted fields |
| Validation runs only in JavaScript | Direct requests bypass checks | Enable server-side validation on transitions and re-check in service |

When a field fails to update, trace the pipeline: which `name` did the HTML render, did the browser send that name/value pair, is the `view-state` model attribute right, does the binder permit that property path, and can the Java property accept the submitted type? Tracing step by step pinpoints the root cause without guesswork.

## 11. Testing HTML-to-Model Mapping

Tests should verify both request structure and resulting model state. Key test cases:

1. **Flat property:** send `note` and confirm `BookingForm.note` updates.
2. **Nested property:** send `customer.name` and `customer.email`, confirming the right `CustomerForm` receives them.
3. **Collection:** send `items[0].quantity`, checking the right element updates; test invalid indices and row caps.
4. **Type conversion:** send valid ISO dates, integers, currency values, and enums; then send malformed strings to test binding errors.
5. **Checkbox:** test both checked and unchecked states so boolean properties update as expected.
6. **Allowlist:** append `totalPrice`, `ownerId`, or undeclared properties and confirm they cannot modify the model.
7. **Validation:** send bindable input that breaks rules; confirm the flow remains in the `view-state` with errors attached to the right fields.
8. **Events:** confirm the form sends the right event ID and transitions advance only when binding/validation pass.

In flow tests, launch the flow, signal events via `MockExternalContext` or simulated requests, and inspect active state and scoped objects. In Spring MVC view integration tests, inspect rendered HTML to verify Spring form tag `path` attributes emit the right `name`s. A unit test on a validator cannot catch a typo in an HTML `name` attribute, so include at least one view- or flow-level test.

## 12. Matching Checklist Before Finalizing a Form

Before wiring a form to a model in Spring Web Flow, go through these steps in order:

1. Identify the model attribute exposed by the `view-state`, e.g., `booking`.
2. List the fields users are genuinely allowed to edit and their matching Java property paths.
3. Verify nested objects and collections are pre-initialized with the right structure.
4. Set HTML `name` equal to each property path; with Spring form tags, use `path` to generate it.
5. Configure a `<binder>` allowlist for updatable properties, especially on forms touching sensitive business data.
6. Configure type conversion and formatting for dates, numbers, enums, and other non-string types.
7. Enable binding/validation on submit transitions and render errors by exact property path.
8. Test valid requests, type mismatches, forged fields, collection indices, and unchecked checkboxes.

When HTML field names accurately mirror model structure, binders enforce tight boundaries, and validation runs server-side, form binding becomes a clean, predictable part of the flow. Developers can trace every input straight to its Java property, know which states preserve it, and pinpoint failures quickly whenever a value fails to bind as expected.
