# Order of Data Binding, Validation, and Transition Processing in Spring Web Flow

A user is entering order details. They submit the form with event `next` to move to the review step. Before the screen changes, the application must read request fields, convert strings into Java types, update the form model, validate the data, and only then execute transition actions. If the address is missing or the quantity is invalid, the flow must keep the user on the current screen to fix it. If they click `cancel`, the application may need to skip binding and validation so incomplete form input does not block cancellation.

Spring Web Flow clearly defines this lifecycle for a `view-state` declaring a `model`. When a view event is submitted, Web Flow **binds data from the view onto the model first, runs validation after binding, and only then lets the event drive a transition if the preceding steps succeeded**. A transition can run actions; an action can accept or prevent leaving the state. Understanding this order prevents bugs such as transition actions reading stale models, Cancel buttons getting blocked by validation, non-form fields getting bound unintentionally, or services persisting data before validation.

This lesson belongs to the **Execution Lifecycle** chapter of the `SPRING_WEB_FLOW` module. It focuses on the relationship **data binding → validation → event/transition → transition actions → next state**, along with `bind`/`validate` options, binder allowlists, error messages, security, and testing.

After this lesson, you will be able to:

- Explain the role of the `model` attribute on `view-state`.
- Describe the sequence of binding, type conversion, validation, and event handling.
- Distinguish type conversion errors, binding errors, validation errors, and business errors.
- Configure `<binder>` to allow only the properties the view is permitted to edit.
- Distinguish `bind="false"` from `validate="false"`.
- Use Bean Validation, convention-based validation methods, or separate validators with `ValidationContext`.
- Display errors using `MessageContext` and message bundles.
- Design transition actions that can block leaving a state when business conditions are not met.
- Test success paths, error paths, Back, Cancel, and same-state event handlers.

## 1. Overview of a `view-state` Lifecycle

When a flow is paused at a `view-state` and the browser submits a request with an event, Web Flow processes it along the following conceptual chain:

1. **Receive view event:** the request is decoded into an event, such as `next`, `back`, or `cancel`.
2. **Bind from view to model:** if the state declares `model` and the event does not disable binding, request parameters are bound onto model properties.
3. **Type conversion:** string values are converted into target types such as `Long`, `BigDecimal`, `LocalDate`, or enums.
4. **Model validation:** after binding succeeds, configured validation mechanisms are invoked unless the event disables validation.
5. **Handle binding/validation errors:** if errors exist, the `view-state` re-renders for the user to fix; normal transitions are not taken.
6. **Select transition by event:** when binding/validation permit continuing, Web Flow selects the transition matching the event in the current state.
7. **Run transition actions:** actions on the transition execute before leaving the state; an action can reject advancing.
8. **Exit state and enter target state:** if the transition is accepted, `on-exit` actions of the current state and entry behavior of the target state execute per lifecycle.
9. **Render or end:** the target state can render a new view, continue through action/decision states, or finish the flow.

```mermaid
flowchart TD
    A["POST view event"] --> B["Read event and active view-state"]
    B --> C{"Event has bind=false?"}
    C -->|Yes| G["Skip binding and validation"]
    C -->|No| D["Bind request to model"]
    D --> E{"Binding and conversion succeeded?"}
    E -->|No| R["Record binding errors, re-render view"]
    E -->|Yes| F{"Event has validate=false?"}
    F -->|Yes| G
    F -->|No| H["Run model validation"]
    H --> I{"Validation errors?"}
    I -->|Yes| R
    I -->|No| J["Handle event, find matching transition"]
    G --> J
    J --> K["Run transition actions"]
    K --> L{"Action accepts transition?"}
    L -->|No| R
    L -->|Yes| M["Exit current state"]
    M --> N["Enter target state"]
    N --> O["Render next view or end"]
```

The diagram shows the standard path for a `view-state` with a model. If a state does not declare `model`, Web Flow does not automatically run this model binding/validation pipeline. A targetless event handler can run actions and re-render the current view itself.

**Point to remember:** validation does not replace transition actions. Validation checks the model after user submission; transition actions typically check business conditions tied to leaving the state, such as checking availability, reserving inventory, or confirming an operation.

## 2. Declaring `model` to Enable Binding and Validation

The `model` attribute on `view-state` specifies the object into which the view binds data. The model can live in a flow-accessible scope such as `flowScope` or `viewScope`.

```xml
<var name="orderForm" class="com.example.order.OrderForm" />

<view-state id="enterDetails"
            view="orders/enterDetails"
            model="orderForm">
    <transition on="next" to="review" />
</view-state>
```

When the view posts back, Web Flow uses `orderForm` to receive form values. After binding, if a compatible validation mechanism is configured for the model, Web Flow runs validation before allowing the event to execute a transition.

Without `model`, request parameters are not automatically bound onto a form object merely because the view has HTML inputs. If data needs processing, the application could read request parameters in an action, but would have to manage conversion, validation, and errors manually. For multi-field forms, using `model` keeps the lifecycle consistent and easier to test.

### Model in Flow Scope or View Scope?

| Scope | Lifetime | When appropriate |
| --- | --- | --- |
| `flowScope` | Exists throughout the flow execution | Forms that must persist across multiple `view-state`s, e.g., order details |
| `viewScope` | Created when entering `view-state` and destroyed when leaving | Models used only on a single screen or an Ajax sequence on that screen |

For example, `orderForm` must retain data when moving from `enterDetails` to `review` and back, so it is usually placed in `flowScope`. A temporary filter or pagination model used only on a results screen can live in `viewScope`.

## 3. Binding and Type Conversion Happen Before Validation

Browsers send form data as strings. Java models can use stronger types:

| Request parameter | Model property type | Binder's job |
| --- | --- | --- |
| `quantity=3` | `Integer` | Convert string `"3"` into integer |
| `unitPrice=125000.50` | `BigDecimal` | Parse string into decimal number |
| `deliveryDate=2026-12-01` | `LocalDate` | Apply an appropriate date formatter/converter |
| `paymentMethod=CARD` | `PaymentMethod` | Convert string into enum |

Web Flow uses Spring's type conversion and formatting system for most conversion needs. Custom converters/formatters can be registered through `ConversionService`. If a string cannot be converted to the target type, binding records a conversion error such as `typeMismatch`.

### Example Model

```java
package com.example.order;

import java.math.BigDecimal;
import java.time.LocalDate;

public class OrderForm {

    private String recipientName;
    private Integer quantity;
    private BigDecimal unitPrice;
    private LocalDate deliveryDate;

    public String getRecipientName() {
        return recipientName;
    }

    public void setRecipientName(String recipientName) {
        this.recipientName = recipientName;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }

    public BigDecimal getUnitPrice() {
        return unitPrice;
    }

    public void setUnitPrice(BigDecimal unitPrice) {
        this.unitPrice = unitPrice;
    }

    public LocalDate getDeliveryDate() {
        return deliveryDate;
    }

    public void setDeliveryDate(LocalDate deliveryDate) {
        this.deliveryDate = deliveryDate;
    }
}
```

The model is an application POJO. Getters/setters allow the binder to update properties after conversion succeeds. Date formatters must be configured to match the strings submitted by the view.

### When Conversion Fails

Suppose the user submits `quantity=abc`:

1. Web Flow locates the binding for property `quantity`.
2. The conversion service cannot convert `"abc"` to `Integer`.
3. A binding error is recorded.
4. Model validation cannot treat that property as a valid `Integer` value.
5. The `view-state` re-renders for the user to correct.
6. The event is not used to leave the state as a valid postback.

This is a data type error, not a business rule error like "quantity must be greater than 0." By contrast, `quantity=-2` succeeds at conversion yet gets rejected by validation.

## 4. Using `<binder>` to Restrict Allowed Properties

Without a `<binder>` declaration, by default all matching public properties on the model can be eligible for binding from the view. This poses risks if the model holds properties users must not edit, such as `approved`, `ownerId`, `discountPercent`, or `totalAmount`.

An explicit binder declaration creates a **property allowlist** permitted to bind in that `view-state`:

```xml
<view-state id="enterDetails"
            view="orders/enterDetails"
            model="orderForm">
    <binder>
        <binding property="recipientName" required="true" />
        <binding property="quantity" required="true" />
        <binding property="unitPrice" required="true" />
        <binding property="deliveryDate" />
    </binder>

    <transition on="next" to="review" />
</view-state>
```

Properties outside the binder are not updated by this view via the declared binding mechanism. This is an essential safeguard against over-posting / mass assignment.

### Example Properties Not Bound From the Browser

Suppose the model also has:

```java
private Long ownerId;
private boolean approved;
private BigDecimal serverCalculatedTotal;
```

These properties are omitted from `<binder>`. Even if a user adds `approved=true` or `serverCalculatedTotal=1` to request parameters, those properties will not bind through the `view-state` configuration above. Services must still resolve the owner and compute totals on the server; binders do not replace authorization or business checks.

### Bindings With Converters and Required Checks

Each binding can specify a converter and `required`:

```xml
<binder>
    <binding property="deliveryDate"
             converter="localDateConverter"
             required="true" />
    <binding property="quantity" required="true" />
</binder>
```

- `converter` selects a registered converter for the property.
- `required="true"` produces an error when the submitted value is null/empty per binding rules.
- If no converter is specified, the default converter for the property type is used.

A binder's `required` check is an input binding check. It does not replace business constraints such as requiring the delivery date to be in the future or checking quantity limits.

## 5. Validation Runs After Binding

Once request data has been bound into the model, Web Flow runs configured validation mechanisms. You can use:

1. **Bean Validation** via annotations on the model.
2. **Convention-based validation methods** on the model.
3. **Separate validator beans** following naming conventions.
4. **Validation groups** when a single model spans multiple `view-state`s.

These mechanisms can be combined; you do not have to pick only one if your application has diverse rules.

### 5.1. Bean Validation

Example model:

```java
import jakarta.validation.constraints.DecimalMin;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;

public class OrderForm {

    @NotBlank
    @Size(max = 100)
    private String recipientName;

    @Positive
    private Integer quantity;

    @DecimalMin("0.01")
    private BigDecimal unitPrice;

    // Getters and setters
}
```

For Spring Web Flow 4.x/Jakarta stacks, the example uses the `jakarta.validation` package. Older Web Flow 2.x projects may use the `javax.validation` namespace; match the namespace to your actual dependencies.

Configuring the validator for the flow builder:

```xml
<webflow:flow-registry id="flowRegistry"
                       flow-builder-services="flowBuilderServices">
    <webflow:flow-location path="/WEB-INF/flows/orders/checkout.xml" />
</webflow:flow-registry>

<webflow:flow-builder-services id="flowBuilderServices"
                               validator="validator" />

<bean id="validator"
      class="org.springframework.validation.beanvalidation.LocalValidatorFactoryBean" />
```

The configured validator applies to the model after binding. Ensure the Bean Validation provider matches the Spring version and API namespace your application uses.

### 5.2. Validation Method on the Model

Web Flow supports a validation method convention tied to the `view-state` ID. If the state ID is `enterDetails`, the model can define:

```java
public void validateEnterDetails(ValidationContext context) {
    MessageContext messages = context.getMessageContext();

    if (deliveryDate != null && deliveryDate.isBefore(LocalDate.now())) {
        messages.addMessage(
            new MessageBuilder()
                .error()
                .source("deliveryDate")
                .defaultText("Delivery date must be today or later.")
                .build()
        );
    }
}
```

Web Flow automatically discovers and invokes the matching method during the `view-state` postback lifecycle, unless validation is disabled for that event. Use `MessageContext` to attach errors to fields or add global messages.

### 5.3. Dedicated Validator Bean

Validation can be separated from the model:

```java
@Component("orderFormValidator")
public class OrderFormValidator {

    public void validateEnterDetails(
            OrderForm orderForm,
            ValidationContext context) {

        if (orderForm.getQuantity() != null
                && orderForm.getQuantity() > 100) {
            context.getMessageContext().addMessage(
                new MessageBuilder()
                    .error()
                    .source("quantity")
                    .defaultText("Quantity exceeds allowed limit.")
                    .build()
            );
        }
    }
}
```

By convention, the bean name is the model expression name with an uppercase suffix `Validator` (starting lowercase: `orderForm` → `orderFormValidator`). The validator can define per-state methods to check only fields edited on that screen.

### 5.4. `ValidationContext` and `MessageContext`

`ValidationContext` provides `MessageContext` for recording errors, along with details about the user-submitted event and current principal. This helps when validation rules depend on which button was clicked or who is acting.

For example, the same form might allow going back without checking every field, while requiring full checks when clicking `next`. Prefer configuring that behavior via the transition's `validate` attribute and keeping critical business rules in services/domain objects.

## 6. Distinguishing Binding Errors From Validation Errors

These two error types occur at different stages:

| Error type | When does it happen? | Example | Is there a new model value? |
| --- | --- | --- | --- |
| Type conversion/binding | While converting request strings and setting model properties | `quantity=abc` for an `Integer` property | Property cannot be updated to a valid value |
| Required binding | When binder checks required fields | `recipientName` empty on a required binding | Binding error is recorded |
| Bean/programmatic validation | After binding succeeds | `quantity=-2` | Model received the value, but the value is rejected |
| Business validation | In service/action based on business state | Out of stock | May need to stay on view and display a message |

When binding fails, model validation cannot act as if all data were valid. When validation reports errors, the `view-state` typically re-renders and shows messages to the user.

### Message Codes for Binding Errors

Web Flow generates message codes for binding errors; for example, if `checkinDate` on model `Booking` has a bad format, it can look up:

```properties
booking.checkinDate.typeMismatch=Check-in date must follow yyyy-MM-dd format.
typeMismatch=Field {0} has an invalid data type.
```

The framework searches specific messages by model/property/error code first, then falls back to generic messages. You can declare flow-level message bundles or configure a shared `MessageSource`.

### Displaying Errors in Views

With JSP Spring form tags:

```jsp
<form:form modelAttribute="orderForm">
    <form:input path="recipientName" />
    <form:errors path="recipientName" cssClass="error" />

    <form:input path="quantity" />
    <form:errors path="quantity" cssClass="error" />
</form:form>
```

Messages added to `MessageContext` can also be rendered via your view technology's message component. Distinguish field-level binding result errors from general messages written to `MessageContext` by actions/validators.

## 7. `bind=false` and `validate=false` Mean Different Things

These two attributes are often confused when configuring Back or Cancel buttons.

| Transition attribute | Data binding? | Model validation? | When to use |
| --- | --- | --- | --- |
| Default | Yes | Yes | Next/Submit button that must update and validate the model |
| `validate="false"` | **Yes** | **No** | Back button that retains newly typed data without forcing every field to pass validation |
| `bind="false"` | **No** | **No** | Cancel button discarding partial form input and leaving the state |

### Example: Back Skips Validation While Still Binding

```xml
<view-state id="enterDetails"
            view="orders/enterDetails"
            model="orderForm">
    <transition on="next" to="review" />
    <transition on="back" to="previousStep" validate="false" />
</view-state>
```

When the user clicks Back, submitted values are still bound onto `orderForm`. Web Flow skips model validation for that event so the user can return even if some fields are incomplete.

### Example: Cancel Skips Both Binding and Validation

```xml
<view-state id="enterDetails"
            view="orders/enterDetails"
            model="orderForm">
    <transition on="next" to="review" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

Cancel does not need to update the form model with half-entered values, nor does it need validation. Thus `bind="false"` fits.

**Consequence:** if the user edits a field and clicks Cancel, the new value is not bound to the model. That is usually desirable for cancellation, but unsuitable if a Back button must keep those edits.

### Do Not Use `bind=false` to Fix Validation Errors

If a Next button fails validation, changing it to `bind="false"` is the wrong fix: the request will stop updating the model. Fix the constraints, form binding, or use `validate="false"` only on events genuinely meant to bypass validation.

## 8. Transition Actions Run After Binding and Validation Pass

Once binding and validation allow continuing, Web Flow processes the event via the matching transition on the current state. A transition can declare one or more actions:

```xml
<view-state id="review"
            view="orders/review"
            model="orderForm">
    <transition on="confirm" to="completed">
        <evaluate expression="orderService.confirm(orderForm, messageContext)" />
    </transition>
</view-state>
```

A transition action can:

- Check business conditions at the moment the user confirms.
- Call a service to reserve items, verify stock, or check limits.
- Add error messages to `MessageContext`.
- Prevent the flow from leaving the current state if the action cannot proceed.

POJO action example:

```java
public boolean confirm(OrderForm form, MessageContext messages) {
    try {
        orderService.confirm(form);
        return true;
    } catch (InventoryUnavailableException ex) {
        messages.addMessage(
            new MessageBuilder()
                .error()
                .defaultText("Insufficient product stock.")
                .build()
        );
        return false;
    }
}
```

With POJO actions, a boolean return value can control the transition: `true` allows proceeding, `false` blocks the transition. String outcomes `success`, `yes`, or `true` are also treated as acceptance; other outcomes can block the transition per transition action rules.

If an action returns an error outcome, the view re-renders and messages should display. When a transition has multiple actions, if one returns an error result, remaining actions in the chain do not execute.

### Distinguishing Validation From Transition Actions

| Validation | Transition action |
| --- | --- |
| Checks model validity after binding | Handles actions tied to changing state |
| Typically checks required, format, range, cross-field rules | Can check inventory, order status, permissions, reservation capability |
| Runs during the model validation lifecycle | Runs only when an event matches a transition with actions |
| Runs before transition execution | Runs before the transition exits the state |
| Should not produce business side effects | Can call services, but needs explicit transactions/idempotency |

Never put irreversible data writes inside validation methods. Validation can re-run on postbacks, Back actions, or retries; validation should strictly inspect without creating side effects.

## 9. Targetless Event Handlers Still Follow the View Lifecycle

A transition without a `to` attribute is called an **event handler**. It handles an event without moving to another state:

```xml
<view-state id="searchResults"
            view="orders/search"
            model="searchCriteria">
    <transition on="nextPage">
        <evaluate expression="searchCriteria.nextPage()" />
        <render fragments="searchResultsFragment" />
    </transition>
</view-state>
```

In a state with a model, binding/validation still apply to the view event per the transition's configuration. Afterward, the action updates the result page and renders the fragment; the state remains `searchResults`.

This is useful for:

- Paginating search results.
- Filtering lists with Ajax.
- Expanding/collapsing panels on the same view.
- Updating auxiliary data without leaving the screen.

If an event handler only performs a UI manipulation that does not require binding the model, configure binding/validation appropriately to avoid running unrelated checks.

## 10. Validation Groups for Multi-Step Forms

One form model can be edited across multiple `view-state`s. Not every constraint needs to run at every step. Bean Validation supports **validation groups**, and Web Flow lets you declare `validation-hints` on a `view-state` or transition.

Example:

```java
public interface ContactStep {}
public interface PaymentStep {}

public class CheckoutForm {

    @NotBlank(groups = ContactStep.class)
    private String email;

    @NotBlank(groups = PaymentStep.class)
    private String cardHolder;

    @NotBlank(groups = PaymentStep.class)
    private String cardToken;
}
```

In the flow:

```xml
<view-state id="contact" model="checkoutForm"
            validation-hints="'ContactStep'">
    <transition on="next" to="payment" />
</view-state>

<view-state id="payment" model="checkoutForm"
            validation-hints="'PaymentStep'">
    <transition on="confirm" to="completed" />
</view-state>
```

`validation-hints` is an expression resolved into the corresponding groups. With the default resolver, Web Flow can locate group types inside the model or by fully qualified name. Check your project's actual resolver configuration and Bean Validation provider.

Validation groups are useful when a model is shared across steps: the contact step validates email; the payment step validates cardholder and token; the final step can validate all data. Even when using groups, services must enforce business invariants at write time.

## 11. Lifecycle Order in a Complete Example

The checkout flow below illustrates binding, validation, transition actions, and target states:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="orderForm" class="com.example.order.OrderForm" />

    <view-state id="enterDetails"
                view="orders/enterDetails"
                model="orderForm">
        <binder>
            <binding property="recipientName" required="true" />
            <binding property="quantity" required="true" />
            <binding property="deliveryDate" />
        </binder>

        <transition on="next" to="review" />
        <transition on="back" to="previousStep" validate="false" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="review"
                view="orders/review"
                model="orderForm">
        <transition on="revise" to="enterDetails" />
        <transition on="confirm" to="confirmOrder">
            <evaluate expression="orderService.checkCanConfirm(orderForm, messageContext)" />
        </transition>
    </view-state>

    <action-state id="confirmOrder">
        <evaluate expression="orderService.confirm(orderForm)"
                  result="flowScope.confirmation" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
    <view-state id="previousStep" view="orders/previousStep" />
</flow>
```

Trace the flow by scenario:

**User clicks Next on `enterDetails`**

1. Request binds to `orderForm`.
2. Required bindings are checked.
3. Model validation runs.
4. If there are no errors, event `next` matches the transition.
5. Flow leaves `enterDetails` and enters `review`.

**User clicks Back**

1. Binding still occurs to retain newly entered values.
2. Validation is skipped due to `validate="false"`.
3. Event `back` returns to the previous state.

**User clicks Cancel**

1. Binding is skipped due to `bind="false"`.
2. Validation is also skipped.
3. Event `cancel` transitions to `end-state` `cancelled`.

**User clicks Confirm**

1. Event is handled in `review`.
2. Transition action `checkCanConfirm` runs and can refuse leaving the state.
3. If accepted, flow moves to `confirmOrder`.
4. `action-state` invokes the confirmation service; outcome `success` moves the flow to `completed`.

This example only illustrates lifecycle ordering. The `orderService` bean, model, and `previousStep` state must be properly implemented/declared in a real flow. For order confirmation, `checkCanConfirm` should be a side-effect-free check; `confirm` needs transactions, authorization checks, state checks, and duplicate-write prevention.

In the `action-state` example, `orderService.confirm` is assumed to return a confirmation object such as `OrderConfirmation`; an object return value maps to event `success`. If the service returns `boolean`, `true` maps to event `yes`, in which case the transition must use `on="yes"`.

## 12. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Omitting `model` while expecting auto-binding | Model does not receive data automatically | Declare `model` or handle request parameters intentionally |
| Leaving default binder on model with sensitive fields | Over-posting / mass assignment | Declare an explicit allowlist via `<binder>` |
| Using `bind="false"` on Back button | Newly typed values are not updated on model | Use `validate="false"` when retaining input without validation |
| Using `validate="false"` on Cancel | Data still binds even though user canceled | Use `bind="false"` to skip binding too |
| Putting side effects inside validation methods | Retries/postbacks may trigger side effects repeatedly | Keep validation read-only; write in transacted services/actions |
| Assuming transition actions run before binding | Action reads stale model data | Remember `view-state` binding and validation run before transitions |
| Ignoring type conversion errors | Model property fails to update properly | Register converters/formatters and show clear messages |
| Validating only on the client | Forged requests bypass checks | Validate server-side and re-check in services |
| Using one generic message for every field | Users struggle to tell which field failed | Attach specific source fields and message codes |
| Running all constraints at every step | Users cannot advance while later-step fields are blank | Use validation groups/hints or per-state validators |
| Transition action mutates data then returns `false` | Side effects may occur even though state did not change | Keep actions atomic, transacted, and clear in outcome |

## 13. Testing the Order of Binding, Validation, and Transitions

Tests must verify **ordering**, not merely the final state. A test suite should cover:

| Scenario | Data/request | Expected outcome |
| --- | --- | --- |
| Valid binding | `quantity` is a valid integer | Model receives the new value |
| Conversion failure | `quantity` is a non-numeric string | Binding error, view stays unchanged |
| Empty required field | `recipientName` is blank | Required error, does not leave state |
| Bean Validation failure | `quantity` is negative | Model receives value, validation rejects it |
| Validation method failure | `deliveryDate` in the past | `MessageContext` has error on `deliveryDate` |
| Event Next | Valid model and `next` event | Transitions to `review` |
| Event Back | Invalid fields, `validate=false` | Binding updates model, Back still runs |
| Event Cancel | Partial form data, `bind=false` | Skips binding/validation, goes to `cancelled` |
| Transition action succeeds | Service check returns `true` | Exits state |
| Transition action rejects | Service check returns `false` and adds message | Stays in current state, shows error |
| Multiple transition actions | First action returns error | Later actions are not invoked |
| Targetless event handler | `nextPage` | Action runs, state stays unchanged, fragment re-renders |
| Binder allowlist | Request sends extra `approved=true` | Undeclared property is not bound |
| Validation groups | Only contact-step fields entered | Contact group passes; payment group not run yet |
| Locale/type conversion | Localized date or currency string | Parsed properly by `ConversionService` |
| Repeated request | Re-send `confirm` event | Service does not create duplicate transactions |

### Testing Order With a Stub

You can use a stub service recording call order:

```java
public class OrderFlowProbe {

    private final List<String> calls = new ArrayList<>();

    public void validateModel(OrderForm form) {
        calls.add("validate");
    }

    public boolean checkCanConfirm(OrderForm form, MessageContext messages) {
        calls.add("transition-action");
        return form.getQuantity() != null && form.getQuantity() > 0;
    }

    public List<String> getCalls() {
        return calls;
    }
}
```

In a flow test, fire events and verify:

- Model holds request values before validation runs.
- Transition actions run only after binding/validation allow advancing.
- When validation fails, transition actions are not called.
- When a transition action rejects, state does not change and messages are recorded.

This describes a testing strategy; concrete test harnesses must use the API of your Web Flow version and configured validators.

### Three-Layer Testing

1. **Unit tests for validators/formatters:** test field rules and conversions in isolation.
2. **Flow execution tests:** signal events and verify model, message context, state, and action order.
3. **MVC integration tests:** submit real HTTP forms via `FlowHandlerAdapter`, verifying parameters, CSRF, redirects, and error rendering.

Flow tests alone do not prove the browser sends the right field names or HTML renders errors properly; integration/E2E tests are needed for the UI layer.

## 14. Practice Exercise: Multi-Step Appointment Form

Create an `appointment` flow with `enterContact`, `chooseSlot`, `review`, and `confirmed`.

1. Create `AppointmentForm` with `email`, `phone`, `appointmentDate`, `timeSlot`, and `adminApproved`.
2. In `enterContact`, declare `model="appointmentForm"` and a binder allowing only `email` and `phone`.
3. Use Bean Validation to validate email and phone; use a per-state validation method for business rules.
4. In `chooseSlot`, allow only `appointmentDate` and `timeSlot` in the binder.
5. Configure transition `back` with `validate="false"` to retain typed data while allowing returning.
6. Configure transition `cancel` with `bind="false"` to cancel without binding partial input.
7. In `review`, have transition `confirm` call a service verifying the slot is still open; if unavailable, record a message and stay in the state.
8. When the check passes, transition to an `action-state` that books the appointment inside a transaction.
9. Write a test submitting an extra `adminApproved=true` parameter and prove the binder prevents clients from updating it.
10. Test conversion failures, validation failures, Back, Cancel, transition action rejections, double submits, and requests missing CSRF in MVC integration tests.

**Self-assessment questions:**

- Why must Web Flow bind the model before validating?
- What happens if binding fails to convert a request parameter?
- Why should model validation never send emails or write to the database?
- How does `bind="false"` differ from `validate="false"`?
- When is a binder allowlist necessary?
- How does Web Flow locate a per-state validation method by naming convention?
- What extra information does `ValidationContext` provide besides `MessageContext`?
- Why can a transition action keep the flow on the current `view-state`?
- Does a targetless event handler change the flow's state?
- How do you block a forged request from updating a server-only property?

## 15. References

- [Spring Web Flow 4.0.2 Reference — Binding to a Model](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/#binding-to-a-model): model binding and validation ordering in `view-state`.
- [Spring Web Flow 4.0.2 Reference — Specifying Bindings Explicitly](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/#specifying-bindings-explicitly): binder allowlists, converters, and required checks.
- [Spring Web Flow 4.0.2 Reference — Validating a Model](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/#validating-a-model): Bean Validation, validation conventions, `Validator`, and `ValidationContext`.
- [Spring Web Flow 4.0.2 Reference — Suppressing Validation](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/#suppressing-validation): skipping validation while still binding.
- [Spring Web Flow 4.0.2 Reference — Transition Actions](https://docs.spring.io/spring-webflow/docs/4.0.2/reference/#transition-actions): actions on transitions and preventing state exits.
- [Spring Web Flow 2.5.1 Reference — Rendering Views](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/views.html): configuring binding, validation, and transitions in legacy apps.

## Key Takeaways

In a `view-state` with a `model`, Spring Web Flow runs **request-to-model binding first, validation after binding, and only then lets the event drive transitions**. Binding errors re-render the view; validation errors likewise keep the user on the current step. `validate="false"` skips validation while still binding data; `bind="false"` skips both binding and validation. Explicit binders restrict updatable properties, mitigating over-posting risks. When a valid event matches a transition, transition actions run before leaving the state and can block the transition via an error outcome. Keep validation purely diagnostic, place side effects inside transacted services/actions, and test both happy and error paths so models, states, and business rules stay consistent.
