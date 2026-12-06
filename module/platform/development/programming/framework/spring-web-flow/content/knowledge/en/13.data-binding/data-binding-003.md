# Assigning inputs to a target object or variable in Spring Web Flow

In **Spring Web Flow** (`SPRING_WEB_FLOW`), data entered by a user on one screen needs to be placed into the **right object or variable** so subsequent states can process it. For example, as a customer moves through **enter shipping details → review → confirm**, the fields `recipient`, `addressLine`, and `packageCount` must populate a model managed inside the flow. Reading HTTP parameters directly in individual controllers risks losing data across steps or bypassing validation checks.

This lesson in the **Data Binding** chapter covers Spring Web Flow's **data binding** mechanism: identifying input sources, choosing assignment targets, declaring a model in `view-state`, restricting bindable properties, converting types, detecting errors, and validating data in subsequent states. It also distinguishes binding a form to a JavaBean from passing inputs when launching a flow or assigning action results to scope variables.

## 1. Input, target, and binding timing

An HTTP request submitted from a form typically contains **character strings**:

```text
POST /checkout?execution=e1s1

recipient=Nguyen%20An
addressLine=12%20Le%20Loi
packageCount=2
_eventId_continue=1
```

`execution` is the key Spring Web Flow uses to resume the **flow execution**; `_eventId_continue` indicates the **event** to trigger. The remaining three parameters are input data. The binder needs to locate the active model, assign each value to the matching property, and convert types when necessary. Values like `e1s1` and the URL are illustrative only.

You can picture the path as follows:

```mermaid
flowchart TD
    A["Form POST: recipient, addressLine, packageCount"] --> B["FlowExecutor restores execution"]
    B --> C["view-state identifies model"]
    C --> D["Binder selects allowed properties"]
    D --> E["Converts types and assigns to model"]
    E --> F{"Binding/validation valid?"}
    F -->|No| G["Stay on view, show errors to user"]
    F -->|Yes| H["Process event and transition to next state"]
```

In a standard `view-state` with a model and binding, when the user submits an event, Web Flow runs the binding/validation phase according to configuration before completing the transition. If errors occur, the view can be re-rendered so the user can fix the data. However, what actually runs and which messages appear still depend on `bind`, `validate` on the transition, and the registered binder and validator.

Three questions to answer when reading a configuration:

1. **Source:** does the input come from a form request, flow startup input, or an action's result?
2. **Target:** a property on a JavaBean, a `flowScope` variable, or another scope?
3. **Rules:** what is responsible for selecting properties, converting types, validating data, and retaining errors?

## 2. Common ways to assign inputs

| Mechanism | Data source | Assignment target | Use case |
| --- | --- | --- | --- |
| `view-state model="shipping"` | Form fields submitted by the browser | Properties of the `shipping` object | Editing a multi-field form across multiple steps |
| `<binder><binding .../></binder>` | Form fields selected by the binder | Allowed property list on the model | Restricting inputs, marking required fields |
| `<input name="productId" .../>` | Input map when the flow **starts** | Flow input variable (defaults to `flowScope` under the input name) | Receiving a product/order ID to open a flow |
| `<evaluate ... result="flowScope.quote"/>` | Expression/service action result | A named variable in `flowScope` | Storing server-computed results |
| `<set name="flowScope.step" .../>` | Configured expression value | Specified target variable | Setting internal control flags/values |

**Form binding is not the same as copying the entire request into flowScope.** The binder operates on the model chosen by `view-state`; `<input>` handles data at flow **initialization**; `<evaluate>`/`<set>` assign expression values wherever they are declared. Each mechanism has its own timing and constraints.

Also do not confuse `requestParameters` with validated data. It is raw input from the request and can be altered arbitrarily by the client. Before feeding it into business logic, always check types, formats, permissions, and validity.

## 3. Creating a JavaBean as the target object

Suppose the user needs to enter shipping information. Create a model class with a no-arg constructor and JavaBean-style getters/setters:

```java
package com.example.checkout;

public class ShippingForm {
    private String recipient;
    private String addressLine;
    private Integer packageCount;

    public ShippingForm() {
    }

    public String getRecipient() {
        return recipient;
    }

    public void setRecipient(String recipient) {
        this.recipient = recipient;
    }

    public String getAddressLine() {
        return addressLine;
    }

    public void setAddressLine(String addressLine) {
        this.addressLine = addressLine;
    }

    public Integer getPackageCount() {
        return packageCount;
    }

    public void setPackageCount(Integer packageCount) {
        this.packageCount = packageCount;
    }
}
```

The `ShippingForm` class is the **assignment target**. When the binder sees parameter `packageCount=2` and that property is allowed to bind, it looks up the matching setter and attempts to convert the string `"2"` to `Integer`. If the user submits `packageCount=abc`, the system should record a type conversion error rather than treating `"abc"` as a valid count.

With property/JavaBean-based binding, **field names in the UI must match property names**. `recipient` corresponds to `setRecipient(...)`; `addressLine` corresponds to `setAddressLine(...)`. The internal Java field name matters less than the getter/setter contract accessible to the binder.

Immutable objects, records, or classes with only parameterized constructors are not automatically equivalent to mutable JavaBeans in this mechanism. If you want to bind directly to them, you must verify and configure a binder/converter strategy supported by your version; for basic examples, mutable JavaBeans make the behavior clear.

## 4. Declaring model and binder in flow XML

The following example is a minimal flow. `<var>` instructs Web Flow to create the model variable when the flow is initialized. `view-state` identifies the target object with `model="shipping"` and the list of valid properties with `<binder>`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd"
      start-state="enterShipping">

    <var name="shipping" class="com.example.checkout.ShippingForm" />

    <view-state id="enterShipping"
                view="checkout/shipping"
                model="shipping">
        <binder>
            <binding property="recipient" required="true" />
            <binding property="addressLine" required="true" />
            <binding property="packageCount" required="true" />
        </binder>

        <transition on="continue" to="review" />

        <transition on="cancel"
                    to="cancelled"
                    bind="false" />
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="back" to="enterShipping" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

Meaning of each part:

- `<var name="shipping" .../>` creates a `shipping` variable holding a `ShippingForm` in flow scope; the model persists so multiple states can share it within the same execution.
- `model="shipping"` tells `view-state` to use that object to receive form data. It is **not a flow ID**.
- `<binding property="recipient" .../>` allows binding `recipient`; likewise for the other two properties.
- `required="true"` marks the input as required in the binder mechanism. Business content checks—such as rejecting whitespace-only strings or requiring a count greater than 0—still need corresponding validation.
- `<transition on="continue" .../>` handles the event when the form is submitted validly to move to `review`.
- `bind="false"` on the `cancel` transition skips form binding when the user cancels; the application should not force valid data entry just to exit the flow.

If you do not declare a binder restricting properties, default binding behavior may allow many writable properties on the model to be populated. For externally exposed forms, explicitly declare the fields to accept in order to reduce the risk of **mass assignment**.

In this example, `shipping` is retained by the flow for the `review` view and server-side actions to read. Having data in the model does not mean the order has been saved to the database; persistence must happen in a dedicated business step.

## 5. JSP form submitting data to the model

In a Spring MVC application using JSP and Spring form tags, the `checkout/shipping` view can use:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="shipping">

    <label for="recipient">Recipient</label>
    <form:input path="recipient" id="recipient" />
    <form:errors path="recipient" cssClass="error" />

    <label for="addressLine">Address</label>
    <form:input path="addressLine" id="addressLine" />
    <form:errors path="addressLine" cssClass="error" />

    <label for="packageCount">Package count</label>
    <form:input path="packageCount"
                id="packageCount"
                type="number" min="1" />
    <form:errors path="packageCount" cssClass="error" />

    <button type="submit" name="_eventId_continue" value="1">
        Continue
    </button>
    <button type="submit" name="_eventId_cancel" value="1">
        Cancel
    </button>
</form:form>
```

Keep four points in mind:

1. `modelAttribute="shipping"` selects the model displayed by Spring form tags. This name must match the `view-state`'s `model` under the active view configuration.
2. `path="packageCount"` generates a field named `packageCount`, matching the `packageCount` property on `ShippingForm`.
3. `action="${flowExecutionUrl}"` uses the **URL to resume the current flow**, containing the framework-managed execution key. Hardcoding `/checkout` as the action may start a brand-new flow instead.
4. `_eventId_continue` and `_eventId_cancel` submit events. They are not properties on `ShippingForm` and should not be treated as form data to persist.

The example uses JSP. If the project uses Thymeleaf or JSF, form syntax differs, but the requirements around model, binding, events, and execution URL still need to be verified for that specific integration.

**Browser check:** open DevTools → Network and inspect whether the POST request contains `recipient`, `addressLine`, `packageCount`, the expected event, and `execution` on the continuation URL.

## 6. Processing sequence when the user clicks Continue

Suppose the flow is currently in `enterShipping`. The user submits:

```text
recipient=Nguyen An
addressLine=12 Le Loi
packageCount=2
_eventId_continue=1
```

Typical logical flow:

1. Web Flow reads the execution key to restore the exact flow and current state.
2. Event `continue` is recognized from the request.
3. The binder locates the `shipping` model and the allowed property list.
4. `"Nguyen An"` is assigned to `shipping.recipient`; `"12 Le Loi"` to `shipping.addressLine`; `"2"` is converted to an integer for `shipping.packageCount`.
5. The binder and validator (if configured) record messages for missing, wrong-type, or invalid data.
6. If not blocked by errors, the flow transitions to `review`; the model data can be used for display/checks before confirmation.

At the `review` step, a service can validate business rules against the bound `ShippingForm` object:

```java
package com.example.checkout;

public final class ShippingRules {
    private ShippingRules() {
    }

    public static boolean packageCountValid(ShippingForm form) {
        return form != null
                && form.getPackageCount() != null
                && form.getPackageCount() > 0;
    }
}
```

The Java snippet above illustrates a plain Java rule, **not the configuration to register a validator in a flow**. In a real project, invoke this rule from a validator/service in the appropriate state and surface clear error feedback to the user via Web Flow's messaging mechanism.

## 7. Type conversion: from HTTP String to typed property

Data from a request is usually a string or array of strings. Yet Java properties can be `Integer`, `BigDecimal`, `LocalDate`, an enum, or a custom type.

| Form input | Target property | Expected result |
| --- | --- | --- |
| `packageCount=2` | `Integer packageCount` | Converts to integer `2` |
| `packageCount=abc` | `Integer packageCount` | Type conversion error; not accepted as a number |
| `packageCount=` | `Integer packageCount` | May become `null`/empty; check `required` and validation |
| `deliveryDate=2026-12-01` | `LocalDate deliveryDate` | Converts properly only if an appropriate converter/formatter exists |
| `shippingMethod=EXPRESS` | `ShippingMethod shippingMethod` (enum) | Depends on converter and valid enum constant name |

Types with special formatting—such as dates, currencies, locale-dependent numbers, or enums with display labels—require **conversion/formatting** configured appropriately for your Spring Web Flow / Spring Framework version. Never assume every date or decimal format is understood automatically.

Three layers of checking can be distinguished:

- **Binding:** did the input reach an allowed assignable property?
- **Conversion:** can the value be converted to the target Java type?
- **Validation:** is the converted value valid according to business rules?

For instance, `packageCount=-3` converts to `Integer` cleanly but is **business-invalid**. Similarly, `recipient="   "` is a valid string by type, yet may be rejected for containing only whitespace.

## 8. Validation and error messages during binding

`required="true"` tells the binder the field must have an input value present, but it does not replace all data rules. For a shipping workflow, you also need rules like:

- `recipient` must not be empty or whitespace-only.
- `addressLine` must contain sufficient detail per application rules.
- `packageCount` must be a positive integer within business limits.
- The delivery address must lie within a supported service area if the workflow requires that check.

In Spring Web Flow, binding, conversion, and validation errors can be added to the **message context** so the view can display them. Invoking a validator may rely on naming conventions, explicit validator configuration, or Bean Validation integration depending on the project's version and setup. Always check how validators are actually registered; do not assume placing annotations on a JavaBean alone guarantees every rule runs.

Example result when submitting `packageCount=abc`:

```text
Request:
    packageCount=abc
    _eventId_continue=1

Binding:
    "abc" cannot be converted to Integer

View:
    Stay on enterShipping
    Display error next to packageCount
    User re-enters a valid number
```

If a form submits the right `execution` and event yet does not move to the next state, check binding/validation before suspecting the navigation URL. The same flow may intentionally re-render the view to protect data integrity.

When the user clicks **Cancel**, the `bind="false"` transition in the example lets them leave the form without forcing the Continue button's binding step to run. Whenever a transition is allowed to skip validation, make sure it cannot accidentally execute business operations that require validated data.

## 9. Assigning flow-startup inputs to target variables

Not all data comes from a form in a `view-state`. When opening a flow, an application might need a **product ID** to load background data from the server. Spring Web Flow supports declaring **flow inputs** with `<input>`:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <input name="productId" type="long" required="true" />

    <on-start>
        <evaluate expression="catalogService.findVisibleProduct(productId)"
                  result="flowScope.product" />
    </on-start>

    <view-state id="details" view="catalog/details" />
</flow>
```

Idea:

1. The flow receives `productId` from the **input map at execution start**; in the default configuration, the input value under that name is placed into `flowScope`.
2. `type="long"` specifies the target type to convert to; `required="true"` requires the input during flow initialization.
3. `catalogService.findVisibleProduct(productId)` uses the typed ID to query the record from the service; the returned result is assigned to `flowScope.product`.
4. The `details` view can read `product` from flow scope using the active view rendering mechanism.

The example does not define a URL or a `request parameter → input map` conversion mechanism for every environment. Depending on the `FlowHandler` and launch mechanism, the application must pass the input value into the appropriate input map. Do not assume every query parameter is automatically accepted or grants access to any ID.

**Access control:** `productId` is external input; the service must verify that the product exists and is public/permitted to view. Converting to `long` does not prove the user is authorized to open that object.

### Assigning an action's result to a variable

`<evaluate>` with `result` fits when **the target is a server-computed value**, such as a price quote calculated for the current user:

```xml
<on-entry>
    <evaluate expression="quoteService.calculate(shipping)"
              result="flowScope.quote" />
</on-entry>
```

This snippet is placed inside a state or configuration block that supports `<on-entry>`. It takes the result from the service and assigns it to `flowScope.quote`; **it does not directly bind a request field to a property**. If `quote` determines the amount payable, calculate the price from backend-verified data and do not allow the form to overwrite `quote.totalPrice`.

You can use `<set>` to assign an internal control variable:

```xml
<on-entry>
    <set name="flowScope.currentStep" value="'review'" />
</on-entry>
```

The target `flowScope.currentStep` is a variable; `'review'` is a string literal in the expression. Do not confuse this assignment mechanism with `view-state`'s automatic binder.

## 10. Choosing the right scope for target variables

Spring Web Flow manages several scopes with different lifecycles:

| Scope | Main lifecycle | When to use |
| --- | --- | --- |
| `requestScope` | Within the single request being processed | Intermediate data that does not need to survive across requests |
| `flashScope` | Short-lived data across render/redirect steps per Web Flow | Post-action notifications or very short-lived temporary data |
| `viewScope` | While a single `view-state` is active | Data serving only that screen |
| `flowScope` | Within a single flow execution | Multi-step forms, selections needed in later states |
| `conversationScope` | Within a related conversation, including parent/child flows where appropriate | Data that needs to be shared across subflows |
| HTTP session | Per HTTP session, managed by the application/container | Session data broader than a single flow when truly necessary |

In the example, `shipping` is declared with `<var>` so it survives across `enterShipping` and `review`. If a form is only needed for a single view, `viewScope` may be a better fit. Conversely, storing every form in the HTTP session risks having different flows accidentally share data if individual executions are not isolated.

**The execution key does not literally contain the form data.** It helps Web Flow restore the execution; model/scope data is managed by the corresponding repository and session mechanism. When a session expires or an execution ends, reusing an old key may fail to restore the previous objects.

## 11. Security when binding client-submitted data

A request may include fields not shown in the UI, for example:

```text
recipient=Nguyen An
addressLine=12 Le Loi
packageCount=2
orderStatus=PAID
unitPrice=0
admin=true
```

Browsers do not prevent users from adding extra parameters such as `orderStatus`, `unitPrice`, or `admin`. If the model used for binding contains sensitive properties and the binder automatically accepts every property with a setter, there is a **mass assignment** risk: client data modifies business state without the server intending it.

To mitigate this risk:

1. **Separate input models from business entities.** `ShippingForm` contains only fields genuinely needed for user input.
2. **Declare `<binder>` with an explicit list of allowed properties** per view-state. If nested properties are needed, open only specific verified paths.
3. **Never trust prices, privileges, or statuses from the request.** Read them from the database or recompute them in a service based on verified identity and permissions.
4. **Enforce authorization in the business layer**, even when an ID converts cleanly; never infer permissions from a flow execution key.
5. **Use CSRF protection** for state-changing requests per your Spring Security configuration; the execution key does not replace a CSRF token.
6. **Control input size and format**, bound overly large values or payload-heavy inputs, and escape rendered content to reduce XSS risk.

For example, even if a request sends `orderStatus=PAID`, that field does not belong to `ShippingForm` and is not in the binding list; payment logic changes order status only after confirmation from the payment service.

## 12. Common errors and troubleshooting guide

| Symptom | Likely cause to check | Fix |
| --- | --- | --- |
| Form renders, but properties remain empty after submit | `path`/input name differs from JavaBean property name; wrong `model`; property lacks a setter | Match field names, getters/setters, `model`, and binder |
| Continue button does not advance to the next step | Conversion or validation failed | Render `form:errors`/message context and check invalid inputs |
| `"abc"` submitted into `Integer` | Conversion failed | Provide valid input, converter/formatter, and error handling |
| Cancel button is blocked by required fields | Cancel transition still runs binding/validation | Apply appropriate `bind="false"`/`validate="false"` policy for Cancel |
| Count is lost when reaching Review state | Model placed in wrong scope or recreated | Use a model in the appropriate scope; avoid resetting per request |
| Submitting form returns to the first step | Continuation URL lacks `execution` or key is invalid | Use `flowExecutionUrl`; check session and request URL |
| Data in two tabs interferes with each other | Unexpected shared object/session | Verify scope lifecycles and how executions are launched |
| Extra sensitive fields in request get assigned | Binder does not restrict properties / model exposes unintended fields | Separate DTO/form, declare a binder whitelist, and validate server-side |

A practical debugging workflow:

```mermaid
flowchart TD
    A["Form submitted but target value is wrong"] --> B{"Did request hit the right execution?"}
    B -->|No| C["Check form action and execution parameter"]
    B -->|Yes| D{"Did view-state select the right model?"}
    D -->|No| E["Fix model and scope"]
    D -->|Yes| F{"Does input match an allowed property?"}
    F -->|No| G["Verify path, setter, binder"]
    F -->|Yes| H{"Did conversion/validation pass?"}
    H -->|No| I["Fix converter, input data, and error messages"]
    H -->|Yes| J["Check transitions and handler logic"]
```

For deeper diagnostics, enable log levels appropriate for your project:

```properties
logging.level.org.springframework.webflow=DEBUG
logging.level.org.springframework.binding=DEBUG
```

Actual logger names and output volume vary by version. When investigating an error, correlate request URL, event, state, field, and the exception/`Caused by` chain. Avoid writing personal form data to shared logs.

## 13. End-to-end testing of input assignment

For the `enterShipping → review → completed` flow, test both happy paths and failure cases:

| Scenario | Input or action | What to verify |
| --- | --- | --- |
| Valid | Recipient/address populated, `packageCount=2`, event `continue` | Model receives properly typed values and moves to `review` |
| Missing required | Omit `recipient` | Does not silently complete; displays appropriate error |
| Wrong type | `packageCount=abc` | Cannot convert to `Integer`; user can correct it |
| Business rule violation | `packageCount=-3` | Validator prevents order confirmation |
| Mid-flow cancel | Event `cancel` with incomplete form | Ends via Cancel path without requiring valid data |
| Unlisted input | Also send `unitPrice=0` or `admin=true` | No sensitive properties are updated |
| Back navigation | From `review`, click `back` | Model preserves entered data as designed |
| Multiple tabs | Launch two separate executions, enter different data | Data stays isolated per execution |
| Session expiration | Submit old key after timeout | Handled/restarted cleanly without corrupt business side effects |

When testing over HTTP, do not hardcode keys. First request the flow launch URL, extract the rendered continuation URL, then POST to that URL with the event and fields. Assert actual model values in the view/business logic alongside the response status. Unit tests for validators are useful, but they do not replace Web Flow tests that verify **binding + event + transition** working together.

## 14. Practice exercise: find the wrong-target assignment bug

Suppose the application defines:

```java
public class ProfileForm {
    private String displayName;

    public String getDisplayName() {
        return displayName;
    }

    public void setDisplayName(String displayName) {
        this.displayName = displayName;
    }
}
```

The flow XML contains:

```xml
<var name="profile" class="com.example.ProfileForm" />

<view-state id="editProfile" model="profile">
    <binder>
        <binding property="displayName" required="true" />
    </binder>
    <transition on="save" to="done" />
</view-state>
```

However, the HTML sends parameter `name=Lan` with `_eventId_save=1`, and after submission `profile.displayName` is still empty.

**Questions:**

1. Identify the **target object** and **target property**.
2. Why does `name=Lan` fail to match the binder configuration?
3. Fix the HTML/JSP so the data is assigned properly.
4. If sending `displayName` still does not advance the state, what else should you check?
5. If the client sends `isAdmin=true`, how should it be handled?

**Solution hints:**

- The target model is the `profile` variable; the bound property is `displayName`.
- `name` and `displayName` are different names, so the binder does not infer they refer to the same field.
- With JSP Spring form tags, use `<form:input path="displayName" />` inside a form with `modelAttribute="profile"`; with plain HTML, use `<input name="displayName" value="Lan" />`, ensuring the form submits to the flow continuation URL.
- If the name matches and it still fails, check the `save` event, the setter, the binding list, conversion/validation errors, messages in the view, and whether the request is resuming the right execution.
- `isAdmin` does not belong to the input model or the allowed property list; the server must enforce authorization in backend logic and never accept this value as a privilege flag.

When working with Spring Web Flow, always trace the chain **request field → view-state model → binder/property → conversion/validation → transition → data scope**. This chain ensures inputs are assigned to the right JavaBean or variable, data persists across multi-step navigation, and client-modifiable values stay under strict control.
