# Binding Nested Properties and Collection Elements

In a multi-step web journey, user input rarely consists solely of simple fields like `name` or `email`. An order form may include a `customer` object, a `shippingAddress`, and an `items` list where each item has its own `quantity`. When moving from an edit screen to a confirmation screen, Spring Web Flow needs to read each field accurately, convert types, update the flow-scoped model, and validate data before allowing a state transition.

The topic of **binding nested properties and collection elements** sits at the intersection of Spring's property path syntax, `view-state model`, `flowScope` lifecycle, the `binder` mechanism, and validation. Mastering these parts lets multi-step forms preserve data without overwriting the wrong element, while preventing users from modifying disallowed business attributes.

## 1. Lesson Objectives

After this lesson, you will be able to:

1. Read and construct field names following conventions like `customer.fullName`, `items[0].quantity`, and `settings[priority]`.
2. Structure a Java model containing nested beans and a `List` for Spring Web Flow data binding.
3. Declare `<view-state model="...">` and use `<binder>` to allow only editable properties.
4. Distinguish binding, type conversion, and validation when a user submits an event.
5. Handle variable-length collections without treating form indices as business IDs.
6. Diagnose null nested paths, out-of-bounds indices, type mismatches, and fields excluded from the binder.
7. Write tests for multi-step forms, including error paths, cancellation, and attempts to inject unauthorized fields.

## 2. Property Paths: From Input Names to Object Structure

Spring uses a dot and square-bracket convention to express paths to Java properties. Field names submitted to the server must match the model structure used by the binder.

| Field name in request | Corresponding model operation | Meaning |
| --- | --- | --- |
| `customer.fullName` | `form.getCustomer().setFullName(...)` | Property of a nested bean |
| `shippingAddress.city` | `form.getShippingAddress().setCity(...)` | Property inside another bean |
| `items[0].quantity` | `form.getItems().get(0).setQuantity(...)` | Quantity of the first element in a List |
| `items[1].quantity` | `form.getItems().get(1).setQuantity(...)` | Quantity of the second element |
| `labels[0]` | `form.getLabels().set(0, ...)` | Direct element of a List |
| `settings[priority]` | `form.getSettings().put("priority", ...)` | Map value for the key `priority` |

These expressions describe **property paths**, not Java access syntax executed verbatim from input. The binder parses the path, locates matching getters/setters or accessors, and converts string HTTP values into target types.

### 2.1. Two Kinds of Square Brackets Are Not the Same

- With a `List` or array, `[0]` and `[1]` represent **indexed positions**, normally zero-based.
- With a `Map`, `[priority]` represents a **key**. A key is not treated as a List position.
- With a `Set`, element order is not an indexed-access contract; avoid building forms around `set[0]`. Use a `List` or a DTO holding an ordered list.

Example JSON to visualize the server-side data:

```json
{
  "customer": {
    "fullName": "Nguyen An",
    "email": "an@example.com"
  },
  "shippingAddress": {
    "street": "12 Nguyen Trai",
    "city": "Ho Chi Minh City"
  },
  "items": [
    { "lineId": 101, "sku": "BOOK-A", "quantity": 2 },
    { "lineId": 102, "sku": "BOOK-B", "quantity": 1 }
  ]
}
```

If the user changes `items[1].quantity` to `3`, the goal is to update **the second element's quantity**. Never interpret the `1` in `[1]` as `lineId=1`.

## 3. Where Does Data Binding Fit in Spring Web Flow?

In Spring Web Flow, a `view-state` can point to the object used as its model:

```xml
<view-state id="editOrder" model="checkoutForm">
    <transition on="review" to="reviewOrder"/>
</view-state>
```

When the view receives an event from a request:

1. Web Flow identifies the active state and the `checkoutForm` model.
2. Request fields are checked against the properties permitted to bind.
3. String values are converted to target types, such as `"3"` to `Integer.valueOf(3)`.
4. Values are assigned to model properties, including nested beans and collection elements if paths are valid.
5. Validation runs per configuration before the event can cause the flow to leave the view-state.
6. If binding or validation fails, the view re-renders with errors so the user can fix them and resubmit.

```mermaid
flowchart TD
    A["HTTP form: customer.fullName,<br/>items[0].quantity"] --> B["view-state model=checkoutForm"]
    B --> C{"Field allowed by binder?"}
    C -->|No| D["Do not update that property"]
    C -->|Yes| E["Resolve nested/indexed path"]
    E --> F["Convert string to Java type"]
    F --> G{"Binding and validation valid?"}
    G -->|No| H["Stay on view, display errors"]
    G -->|Yes| I["Trigger event and choose transition"]
    I --> J["reviewOrder or target state"]
```

**Distinction from flow input:** `<input name="cartId">` at the `<flow>` level receives data when **launching the flow**, whereas `model="checkoutForm"` binds data submitted **from the current view**. They are two different moments and contracts.

## 4. Preparing a Java Model with Nested Beans and a List

The running example throughout this lesson is a form for editing an order that already has two product lines. A service returns a form DTO instead of exposing database entities directly as the model.

```java
package example.checkout;

import java.io.Serializable;
import java.util.ArrayList;
import java.util.List;

// For Spring 6/Jakarta Validation use jakarta.validation.*.
// Older Spring projects may use javax.validation.* accordingly.
import jakarta.validation.Valid;
import jakarta.validation.constraints.Email;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;

public class CheckoutForm implements Serializable {

    @Valid
    private CustomerForm customer = new CustomerForm();

    @Valid
    private ShippingAddressForm shippingAddress = new ShippingAddressForm();

    @Valid
    private List<LineForm> items = new ArrayList<>();

    public CustomerForm getCustomer() {
        return customer;
    }

    public ShippingAddressForm getShippingAddress() {
        return shippingAddress;
    }

    public List<LineForm> getItems() {
        return items;
    }

    public static class CustomerForm implements Serializable {
        @NotBlank
        private String fullName;

        @NotBlank
        @Email
        private String email;

        public String getFullName() {
            return fullName;
        }

        public void setFullName(String fullName) {
            this.fullName = fullName;
        }

        public String getEmail() {
            return email;
        }

        public void setEmail(String email) {
            this.email = email;
        }
    }

    public static class ShippingAddressForm implements Serializable {
        @NotBlank
        private String street;

        @NotBlank
        private String city;

        public String getStreet() {
            return street;
        }

        public void setStreet(String street) {
            this.street = street;
        }

        public String getCity() {
            return city;
        }

        public void setCity(String city) {
            this.city = city;
        }
    }

    public static class LineForm implements Serializable {
        // Created by the service from trusted order data.
        private Long lineId;
        private String sku;

        @NotNull
        @Min(1)
        private Integer quantity;

        public LineForm() {
        }

        public LineForm(Long lineId, String sku, Integer quantity) {
            this.lineId = lineId;
            this.sku = sku;
            this.quantity = quantity;
        }

        public Long getLineId() {
            return lineId;
        }

        public String getSku() {
            return sku;
        }

        public Integer getQuantity() {
            return quantity;
        }

        public void setQuantity(Integer quantity) {
            this.quantity = quantity;
        }
    }
}
```

A new `CheckoutForm` pre-creates `customer`, `shippingAddress`, and `items` so basic paths have targets for binding. When the service loads an order, it populates the actual `LineForm` objects representing lines the user is permitted to edit:

```java
CheckoutForm form = new CheckoutForm();
form.getItems().add(new CheckoutForm.LineForm(101L, "BOOK-A", 2));
form.getItems().add(new CheckoutForm.LineForm(102L, "BOOK-B", 1));
// In a real application, the list comes from authorization-checked order data.
```

In this example, `lineId` and `sku` have only getters, while `quantity` has a setter. That provides one layer of DTO protection; the next section adds the allowed-binding list on the `view-state`.

### 4.1. Why Not Use a JPA Entity as the Form?

An entity object may include `orderId`, `unitPrice`, `total`, `paid`, `ownerId`, or relationships to other entities. Accidentally binding these properties directly from a request lets users submit extra fields to modify data never shown in the UI. A DTO containing only editable input plus an explicit binding list narrows the scope. On save, the service reloads the entity from the database by an authorization-checked ID and applies valid changes.

## 5. Flow XML: Intentional Binding for Nested Properties

Suppose checkout already contains **two** order lines as above. The flow below allows editing only full name, email, address, and the two lines' quantities:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Flow launch input, distinct from form binding. -->
    <input name="cartId" type="long" required="true" />

    <on-start>
        <evaluate expression="checkoutService.loadEditableDraft(cartId)"
                  result="flowScope.checkoutForm" />
    </on-start>

    <view-state id="editOrder" model="checkoutForm">
        <binder>
            <binding property="customer.fullName" required="true" />
            <binding property="customer.email" required="true" />
            <binding property="shippingAddress.street" required="true" />
            <binding property="shippingAddress.city" required="true" />

            <!-- Illustrative example with exactly two lines already in the model. -->
            <binding property="items[0].quantity" required="true" />
            <binding property="items[1].quantity" required="true" />
        </binder>

        <transition on="review" to="reviewOrder" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="reviewOrder">
        <transition on="back" to="editOrder" />
        <transition on="confirm" to="placeOrder" />
    </view-state>

    <action-state id="placeOrder">
        <evaluate expression="checkoutService.place(checkoutForm)"
                  result="flowScope.orderId" />
        <transition on="success" to="placed" />
    </action-state>

    <end-state id="placed">
        <output name="orderId" value="flowScope.orderId" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

**Example scope note:** `<binding property="items[0].quantity"/>` and `items[1].quantity` make sense only when the service reliably supplies two lines and the view renders those two lines. They do **not** automatically configure a `List` of arbitrary size. For dynamic collections, design how allowed fields and list structure are managed separately; see section 10.

### 5.1. Meaning of `<binder>`

By Web Flow rules, if a `view-state` does **not** declare `<binder>`, public properties of the model can become default bind candidates. When `<binder>` is present, only declared bindings are accepted. This is especially helpful for nested properties and collections, where an unexpected path could mutate internal objects.

`required="true"` on `<binding>` requires a non-empty value during binding; it does not replace all business validation. For example, quantity `-2` is an integer that converts cleanly, yet `@Min(1)` is still required to reject it.

### 5.2. Do Not Prefix Field Paths with the Model Name

`model="checkoutForm"` already selects the **root object**. Child fields use:

```text
customer.fullName
shippingAddress.city
items[0].quantity
```

Do not prepend `checkoutForm.` to form `checkoutForm.customer.fullName`, unless the model genuinely has an extra nested property with that name. The model name is the starting point; field paths are relative to that object.

## 6. JSP View: Field Names Matching Property Paths

When Spring Web Flow integrates with Spring MVC using JSP/Spring form tags, an illustrative view can be written as:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<form:form modelAttribute="checkoutForm"
           action="${flowExecutionUrl}" method="post">

    <label>Full Name</label>
    <form:input path="customer.fullName" />
    <form:errors path="customer.fullName" cssClass="error" />

    <label>Email</label>
    <form:input path="customer.email" />
    <form:errors path="customer.email" cssClass="error" />

    <label>Street</label>
    <form:input path="shippingAddress.street" />
    <form:errors path="shippingAddress.street" cssClass="error" />

    <label>City</label>
    <form:input path="shippingAddress.city" />
    <form:errors path="shippingAddress.city" cssClass="error" />

    <c:forEach items="${checkoutForm.items}" var="line" varStatus="row">
        <p><c:out value="${line.sku}"/></p>
        <label>Quantity</label>
        <form:input path="items[${row.index}].quantity" />
        <form:errors path="items[${row.index}].quantity"
                     cssClass="error" />
    </c:forEach>

    <button type="submit" name="_eventId_review">Review Order</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
```

`row.index` starts at 0. On the first row, the Spring form tag generates the field corresponding to `items[0].quantity`; on the second row, `items[1].quantity`. `<form:errors>` tags display errors by matching property paths (requiring validation/message handling configured for your view technology).

Note that this JSP snippet only illustrates connecting the form to the flow. The application must provide a view resolver, JSTL, and proper MVC/Web Flow setup. With Thymeleaf or JSF, view syntax differs, but the concept of **paths to model properties** remains the same.

### 6.1. What Does the Request Actually Send?

Suppose the user updates the book quantities to 3 and 5. The form payload looks like:

```text
customer.fullName=Nguyen An
customer.email=an%40example.com
shippingAddress.street=12+Nguyen+Trai
shippingAddress.city=Ho+Chi+Minh+City
items[0].quantity=3
items[1].quantity=5
_eventId_review=
```

Web Flow identifies the `review` event from the button name, binds permitted fields onto `checkoutForm`, and then decides whether to transition to `reviewOrder` or re-render `editOrder`.

Fields may be URL-encoded over HTTP; Spring reads decoded parameter names. When debugging, inspect actual field names under **Network → Form Data** rather than inferring them from visible page text.

## 7. Conditions for Nested Property Paths to Work

A property path like `customer.fullName` requires reachability along every segment of the object graph:

1. The root model `checkoutForm` must be created and present in the right scope.
2. `checkoutForm.getCustomer()` must return an accessible object; if it is `null`, the binder needs a creation mechanism or binding will fail.
3. `CustomerForm` must have a writable `fullName` property according to the JavaBeans/accessor mechanism in use.
4. The request value must be convertible to the target property's type.
5. The binding path must be permitted by `<binder>` and application access restrictions.

### 7.1. Avoiding Null Nested Beans

Error-prone model example:

```java
public class UnsafeCheckoutForm {
    private CustomerForm customer; // Not initialized.

    public CustomerForm getCustomer() {
        return customer;
    }
}
```

When a request sends `customer.fullName` while `customer == null`, behavior depends on the binder and auto-grow settings. You may hit nested-path access failures or silent non-binding.

A clearer initialization:

```java
private CustomerForm customer = new CustomerForm();
```

Spring Framework's `DataBinder` / `BeanWrapper` supports **auto-grow nested paths** under certain configurations; for instance, `DataBinder` can instantiate a child bean or expand a List. However, do not assume every Spring Web Flow setup and view technology shares identical auto-grow behavior. Preparing a well-structured model in a service and testing against your actual runtime configuration is the most predictable approach.

### 7.2. Getters/Setters and Collection Types

With a List of beans, the binder must be able to fetch each element and update properties inside it. Declarations like the following are easiest to work with:

```java
private List<CheckoutForm.LineForm> items = new ArrayList<>();
```

Compared to an unordered `Set`, a `List` lets the view iterate sequentially and emit `items[0]`, `items[1]`. If a getter returns a fresh copy of the list on every invocation, the binder may mutate a copy and discard the changes. Ensure getters reflect **the exact model state held by the flow**.

## 8. Collections: List, Array, and Map

### 8.1. Lists and Arrays Use Indices

`items[0].quantity` retrieves the first element of the List and updates its `quantity` property. Arrays follow similar index syntax. If an index is negative, out of bounds, or points to a `null` element, binding may fail.

Never assume sending `items[1000].quantity` will automatically create 1,001 valid lines. Auto-grow settings, collection size limits, element instantiation capabilities, and binding permissions differ across backends. Even when auto-growth is supported, applications must cap how many lines a user can edit.

### 8.2. Maps Use Keys

Model example:

```java
private Map<String, String> deliveryInstructions = new HashMap<>();
```

A field like `deliveryInstructions[home]` targets the value for key `home`. This works well when forms have options under fixed keys. However, if keys are fully user-controlled and the application does not restrict allowed keys, requests can insert or overwrite unexpected entries.

When business keys are needed, consider a DTO with fixed keys or validate keys in the service. **List indices must never substitute for database IDs**, and **Map keys must not be treated as trustworthy** merely because they appear in a property path.

### 8.3. Index vs. Business ID Are Two Separate Concepts

Suppose:

| Position in form | `lineId` in database | `sku` | `quantity` |
| --- | --- | --- | --- |
| `items[0]` | 101 | BOOK-A | 2 |
| `items[1]` | 102 | BOOK-B | 1 |

If the first line is deleted and the form re-renders, the line with `lineId=102` moves from `items[1]` to `items[0]`. The backend must identify which line the user edited using a **verified lineId**, never by inferring an ID from the current index.

At the save step, the service should reload the line items belonging to the cart, verify ownership/permissions, and match existing IDs. The index is solely a technical coordinate used while binding the request.

## 9. Binding, Type Conversion, and Validation Are Three Distinct Layers

Suppose `items[1].quantity` in the model has type `Integer`.

| Form-submitted value | Binding/type conversion | Validation | Desired outcome |
| --- | --- | --- | --- |
| `"5"` | Converts to `Integer(5)` | Valid if rules allow | Can proceed to `reviewOrder` |
| `"abc"` | Fails to convert to Integer | No typed value available for full validation | Re-render view with type mismatch error |
| `"-2"` | Converts to `Integer(-2)` | Violates `@Min(1)` | Re-render view with business/constraint error |
| Empty string | Depends on converter, may become null | Violates `@NotNull` / `required` | Prompt user to enter quantity |
| `"99999999"` | May convert to Integer | Must check order limits and inventory | Reject if over policy limit |

**Binding** assigns request data to the model. **Type conversion** is part of that step, turning strings into typed values. **Validation** checks data correctness after conversion, including constraints on child beans and entire collections.

### 9.1. `required` Does Not Replace Business Rules

`<binding property="items[0].quantity" required="true"/>` catches missing/empty input during a binding pass. It does not check inventory, per-customer purchase limits, SKU minimums, or order totals. Those checks belong in bean validation or services.

### 9.2. Nested Validation Requires Cascading

In the illustrative DTO, `@Valid` is placed on `customer`, `shippingAddress`, and `items` to indicate intent to validate nested objects when Bean Validation runs. Do not place `@NotBlank` on `CustomerForm.fullName` and assume the root validator automatically descends into child beans without cascading configured.

Across Spring Web Flow versions, verify your Validation provider, annotation namespace (`jakarta.validation` vs. `javax.validation`), and validator strategy attached to the view. Adding `@Valid` alone does not fix an application that lacks wired validation.

### 9.3. Order-Wide Validation

Some rules cannot be expressed via `@Min` on individual lines:

- The list must contain at least one valid line.
- Every `lineId` must belong to the current user's cart.
- Duplicate SKUs are disallowed if business rules forbid them.
- Item quantities and total count do not exceed order caps.
- Shipping address is within a serviceable region.

Run these checks in validators/services at the appropriate time; many rules must be re-verified at save time because stock and permissions can change while the flow is running.

## 10. Dynamic Collections: Adding, Removing, Reordering

This is the most error-prone area when multi-step forms lack a fixed row count.

### 10.1. Why Two Fixed Bindings Cannot Scale Forever

```xml
<binder>
    <binding property="items[0].quantity"/>
    <binding property="items[1].quantity"/>
</binder>
```

This example publishes only two paths. When a third row exists, `items[2].quantity` does not automatically become a valid binding merely because the browser rendered an extra input box.

Do not assume `<binding property="items[*].quantity"/>` is accepted by Web Flow as a wildcard for every item. Wildcard syntax and allowed-field pattern support depend on the underlying binder implementation; verify API/configuration and write integration tests before relying on it.

### 10.2. Mutating Collection Structure Server-Side

For forms that allow adding a new row, a controllable pattern is using a **dedicated event** asking a service to modify the list and then re-rendering the form from the updated model:

```xml
<view-state id="editOrder" model="checkoutForm">
    <!-- View bindings are designed around the permitted structure. -->
    <transition on="addLine" to="editOrder" validate="false">
        <evaluate expression="checkoutService.addEditableLine(checkoutForm)" />
    </transition>
    <transition on="review" to="reviewOrder"/>
</view-state>
```

This snippet illustrates a structural-change event; it is not a complete dynamic-binder solution on its own. Decide explicitly:

- Should fields the user is currently typing be bound before adding a line?
- If an existing field fails type conversion, should `addLine` still proceed?
- Which new paths will the view expose on re-render?
- Does the service enforce line count limits and whether the user may add lines?

If you want to preserve user-entered values that are not yet valid, design how they survive re-render and binding errors. Setting `bind="false"` on `addLine` skips updating newly submitted data, which can discard unsaved edits on the form.

### 10.3. Removing Elements by Verified ID

Suppose the UI has a "Remove line 101" button. Avoid sending only index 0 and deleting the element blindly without verifying context, because in another tab or after list reordering, index 0 could refer to a different line.

A sensible workflow:

1. Receive the delete command along with `lineId` or a stable line identifier.
2. Service confirms that the line belongs to the active draft/cart and the user is allowed to remove it.
3. Service removes or marks the line deleted per domain logic and rebuilds the DTO list.
4. Re-render the form with updated indices reflecting the current list.
5. On the next submit, the binder and service re-validate the active structure.

Never treat a hidden input `lineId` as proof of ownership. Hidden fields can still be altered by the client.

### 10.4. When Lists Become Too Dynamic

When element counts, positions, and types change frequently, consider dedicated UI/APIs for adding/editing/deleting lines while keeping the flow for high-level navigation steps. That reduces the need to expose all nested/indexed properties of a large DTO to a single request. Choose based on UX, validation, and draft-saving requirements.

## 11. Defending Against Mass Assignment and Field Injection

Suppose an attacker opens DevTools and injects:

```text
items[0].quantity=2
items[0].sku=FREE-GIFT
items[0].lineId=999
unitPrice=0
customer.isVip=true
```

If the model exposes writable properties and the view does not restrict binding, fields absent from the UI risk being assigned. Spring Web Flow notes that without a declared binder, public model properties can become default binding candidates.

Layered defenses:

1. **Dedicated form DTO:** Do not expose domain entities or fields governing pricing, roles, or payment status.
2. **Explicit binder:** Declare only the property paths this view is permitted to edit.
3. **Minimal setters:** For read-only fields like `sku` and `lineId`, omit unnecessary setters.
4. **Service re-verification:** Prices, totals, inventory, cart ownership, and line relationships must come from trusted sources.
5. **Collection bounds:** Reject oversized indices, excessive row counts, and unauthorized keys.
6. **Test forged requests:** Submit unauthorized fields directly outside the HTML UI to confirm important state stays unchanged.

Using `readonly`, `disabled`, or CSS-hidden inputs alone **does not** protect data: clients can still craft arbitrary HTTP requests.

## 12. `flowScope` Lifecycle and Impact on Multi-Step Forms

Suppose `checkoutForm` is created in `<on-start>` and stored in `flowScope`. It can be reused as the flow moves from `editOrder` to `reviewOrder` and back to `editOrder`:

```mermaid
flowchart LR
    A["on-start: load checkoutForm"] --> B["editOrder: bind fields"]
    B -->|"review"| C["reviewOrder: read model"]
    C -->|"back"| B
    C -->|"confirm"| D["placeOrder: validate and save"]
    D --> E["end-state: placed"]
```

Do not reload `checkoutForm` from the database on every return to the view if the goal is to keep the user's temporary edits. Conversely, when the user clicks "Place Order", the service must re-check time-sensitive values (stock, prices, permissions) before committing the transaction.

With default flow execution persistence/restoration, objects in `flowScope` generally must be `Serializable`. The DTO above implements `Serializable` to illustrate this requirement. Avoid storing an `EntityManager`, database connection, or stream inside the form.

### 12.1. Multiple Tabs and Stale Data

If the same user opens the same draft in two tabs, each tab may resume a different execution/snapshot or concurrently update the same server resource. List indices in an older tab may no longer match the current structure. Combine draft version checking, line ID verification, and service-layer conflict handling; never treat `flowScope` as a data lock.

## 13. Cancel and Back Buttons: Intentional `bind`/`validate` Decisions

Suppose a user enters `items[0].quantity=abc` and clicks Cancel. The Cancel button may need to exit even when the quantity format is invalid:

```xml
<transition on="cancel" to="cancelled"
            bind="false" validate="false" />
```

Conversely, clicking Review must bind and validate:

```xml
<transition on="review" to="reviewOrder" />
```

For Back, needs may vary:

```xml
<transition on="back" to="previousStep"
            validate="false" />
```

`validate="false"` disables validation, yet **does not inherently skip type conversion/binding**. If the goal is to leave the form regardless of what the user typed, consider `bind="false"` while understanding that unsubmitted browser edits may not be saved to the model. Always verify exact behavior in your Web Flow version and view technology.

## 14. Note Differences Between Web Flow Binding and Spring MVC Binding

An application using both Spring MVC and Spring Web Flow can still use different binding mechanisms depending on view technology and configuration. With `MvcViewFactoryCreator`, Web Flow offers `useSpringBinding` to use Spring MVC's `BeanWrapper`-based binding instead of the default view EL mechanism.

Illustrative configuration:

```xml
<bean id="mvcViewFactoryCreator"
      class="org.springframework.webflow.mvc.builder.MvcViewFactoryCreator">
    <property name="viewResolvers">
        <list>
            <ref bean="viewResolver" />
        </list>
    </property>
    <property name="useSpringBinding" value="true" />
</bean>
```

Behaviors such as auto-growing nested objects, expanding collections, index limits, and error messages depend on which binding path is active. Spring Framework documentation on `DataBinder`/`BeanWrapper` provides solid grounding for property paths, but do not assume every `@InitBinder` setting in a Spring MVC controller applies automatically to every Spring Web Flow `view-state`.

When using dynamic collections or complex paths, check specifically:

- Web Flow version and Spring Framework version.
- View technology: JSP/MVC, Thymeleaf, JSF, or another engine.
- `MvcViewFactoryCreator` and its `useSpringBinding` setting.
- `ConversionService`, formatters, validators, and binder configuration.
- How field names are rendered and which actual request parameters are submitted.

## 15. Typical Errors and How to Diagnose Them

| Symptom | Possible cause | How to check |
| --- | --- | --- |
| `customer.fullName` does not update | `customer` is null or property is not writable | Getters/setters, child bean initialization |
| `items[0].quantity` stays unchanged | Wrong field name, property missing from binder | HTML/Network tab, `<binding property="...">` |
| First row updates but third row does not | Binder lists only indices 0 and 1 | Actual element count and allowed-field config |
| Error accessing `items[5]` | List lacks enough elements or binder does not auto-grow | List size, binding config, index limits |
| Sending `quantity=abc` keeps view unchanged | Converting String to Integer failed | Type mismatch error and `form:errors` |
| Sending `quantity=-1` keeps view unchanged | `@Min(1)` or validator rejected it | Validation message on element |
| Wrong row's quantity gets modified | Collection reordered while using stale indices | Compare line ID and draft version |
| Clicking Cancel shows quantity error | Transition still binds/validates data | `bind="false"`, `validate="false"` |
| `unitPrice` unexpectedly changes | Model exposes property and binder is too permissive | DTO/binder allowlist; field injection tests |
| Form loses data when navigating back | Model recreated on each render/state entry | Where model is loaded, scope, and transitions |
| Works in MVC controller but fails in flow | Different binder/view factory mechanics | `MvcViewFactoryCreator` and integration tests |

### 15.1. Repeatable Debugging Workflow

1. Identify flow ID, state ID, and the object declared in `model`.
2. Inspect model values/structure before submit: are nested beans created, and how many elements are in the List?
3. Inspect request parameter names in Network; check dots and square brackets.
4. Match each field against `<binder>` for the active state.
5. Check for type conversion or binding errors before looking at validation.
6. Check validation results, especially on nested beans/List elements.
7. If binding succeeded, verify the event and transition moving the flow to the next state.
8. When data updates the wrong row, compare view indices with line IDs and the server model at submit time.

You can enable development-level logging:

```properties
logging.level.org.springframework.webflow=DEBUG
logging.level.org.springframework.binding=DEBUG
```

Exact logger names depend on version. Never log raw passwords, tokens, payment details, or full user forms when debugging. Focus on field names, error types, and technical IDs.

## 16. Testing Nested/Collection Binding

Combine Java model tests, Spring Web Flow test utilities, and HTTP/view integration tests. Each catches different bugs.

### 16.1. Test Matrix

| Case | Input / action | Expectation |
| --- | --- | --- |
| Valid nested bean | `customer.fullName=An` | Corresponding property updates |
| Two List elements | `items[0].quantity=3`, `items[1].quantity=5` | Exact two lines update |
| Single field submitted | Only `items[0].quantity=3` | Other fields follow required/binder config without index assumptions |
| Non-numeric value | `items[1].quantity=abc` | Binding reports error; does not advance to review |
| `@Min` violation | `items[1].quantity=-1` | Validation reports error |
| Missing child bean | `customer=null` at start | Test surfaces model setup / auto-grow issue |
| Out-of-bounds index | `items[99].quantity=3` | Does not create or alter unauthorized rows |
| Field outside binder | `items[0].sku=FAKE` | SKU remains unchanged |
| Server-only field | `unitPrice=0` | Price comes from service/database, unaffected by form |
| Cancel on invalid input | `quantity=abc` + `cancel` event | Ends cancelled if transition skips binding |
| Return to edit screen | `reviewOrder` → `editOrder` | Previously bound data remains in the model |
| List reordered | Two rows swap positions after an action | Quantity never applies to the wrong line ID |
| Session restored | Suspend → resume flow | Model retains needed data; no serialization errors |

### 16.2. Example Testing Property Paths at the Java Level

A `BeanWrapper` unit test checks nested/indexed paths without booting Web Flow:

```java
import org.springframework.beans.BeanWrapper;
import org.springframework.beans.PropertyAccessorFactory;

CheckoutForm form = new CheckoutForm();
form.getItems().add(
        new CheckoutForm.LineForm(101L, "BOOK-A", 2));

BeanWrapper accessor =
        PropertyAccessorFactory.forBeanPropertyAccess(form);

accessor.setPropertyValue("customer.fullName", "Nguyen An");
accessor.setPropertyValue("items[0].quantity", 3);

assertEquals("Nguyen An", form.getCustomer().getFullName());
assertEquals(3, form.getItems().get(0).getQuantity());
```

This test proves property paths work against an initialized JavaBean model. It **does not replace** Web Flow tests, because `<binder>`, events, validation, and view factories add extra processing layers.

### 16.3. Testing with Real Requests

An integration test should submit the form to the exact flow execution URL, e.g. with two inputs:

```text
items[0].quantity=3
items[1].quantity=5
_eventId_review=
```

Then verify:

1. The flow advances to `reviewOrder` when data is valid.
2. The model inside the flow preserves each line ID's quantity accurately.
3. Resubmitting with `items[0].quantity=abc` keeps the view with errors.
4. Sending fields outside the binder (`items[0].sku`, `unitPrice`) does not alter critical data.
5. Testing with a List size other than two ensures collection binding rules behave as designed.

## 17. Practice Exercise

Design a multi-step course registration form with:

- `student.fullName` and `student.email`.
- `contactAddress.city` and `contactAddress.country`.
- An `enrollments` list where each element has `courseId` (server-only) and `credits` (user-selected).
- `continue`, `back`, and `cancel` buttons.

Requirements:

1. Create a Java DTO with required getters/setters and initialize at least two elements in `enrollments`.
2. Declare `view-state model="registrationForm"` with a binder permitting only edits to full name, email, address, and `credits` of the two pre-assigned elements.
3. Write two HTML/JSP inputs named `enrollments[0].credits` and `enrollments[1].credits`.
4. Enforce that `credits` is an integer between 1 and 6 and total credits do not exceed 18.
5. Design `cancel` handling so users can exit even when validation errors are present.
6. Describe how to add a third course without relying on client-fabricated indices.
7. Write a test submitting `enrollments[0].courseId=999` and prove users cannot alter the assigned course.

**Self-check questions:** Is `enrollments[1]` the same as course ID 1? If the form sends `enrollments[2].credits` when the server has only two elements, how do you handle it? Why is `@NotNull` insufficient to guarantee a user is allowed to register for a course?

## 18. Key Takeaways

- Dots in `customer.fullName` navigate to a child bean; `[0]` in `items[0].quantity` addresses a List/array element; `[key]` in a Map addresses a key.
- Declare `model` on `view-state` so Web Flow binds requests to the state's form object; successful binding and validation normally precede taking transitions.
- Initialize nested beans and well-structured lists before rendering; do not rely entirely on auto-grow for correctness.
- `<binder>` declares editable fields. For dynamic collections, design how real paths are provisioned/bounded rather than assuming wildcards are always supported.
- Form indices are positions, not business IDs. Services must verify permissions, line IDs, and server-only fields before saving.
- `required`, conversion, and validation solve different problems; all three are needed in a safe multi-step form.
- For Cancel/Back buttons, decide explicitly whether to bind/validate to avoid losing data or blocking navigation.
- `BeanWrapper` tests verify property paths, but you also need Web Flow integration tests to cover binders, validation, views, and flow execution.

### References

- [Spring Web Flow Reference Guide 3.0.x — Rendering Views, Binding to a Model, and Specifying Bindings Explicitly](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/)
- [Spring Framework Reference — Data Binding, Nested/Indexed Properties](https://docs.spring.io/spring-framework/reference/core/validation/data-binding.html)
- [Spring Framework Reference — Spring MVC Data Binding and Allowed Fields](https://docs.spring.io/spring-framework/reference/web/webmvc/mvc-data-binding.html)
- [Spring Web Flow — MvcViewFactoryCreator Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/mvc/builder/MvcViewFactoryCreator.html)
