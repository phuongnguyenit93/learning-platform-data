# Validation Timing After Model Binding

In **Spring Web Flow**, a form is usually just one step in a journey consisting of multiple screens and automated operations. The user enters information in a `view-state`, clicks a button that triggers an **event**, and the flow selects a **transition** to move to the next state. Between receiving the request and executing the transition, two tasks determine data quality: **binding** input data into the model and **validating** the newly bound model.

The topic of the **Data Validation** chapter is **validation timing after model binding**: where data is converted, assigned to the model, and validated; which errors force the user to stay on the current screen; and when it is safe to move to the next step, call an `action-state`, or enter a `subflow`. Understanding this sequence keeps Spring Web Flow configurations clear and avoids rewriting form handling across multiple Spring MVC controllers.

## 1. Where does validation occur in the view-state lifecycle?

Consider a shipping information screen. The user submits:

```text
_eventId_next=...
quantity=3
addressLine=12 Nguyen Hue
deliveryMethod=EXPRESS
```

Here `_eventId_next` is one way to send the `next` event following Web Flow's convention; the exact event-submission mechanism depends on the view technology and how buttons are rendered. For a `view-state` with a model, the typical processing flow is:

1. Web Flow receives the request, restores the current **flow execution**, and identifies the event submitted from the view.
2. For a transition that allows binding, the framework performs **model binding**: extracting allowed fields, converting HTTP values, and assigning them to the model.
3. Conversion or binding errors are recorded; if execution cannot proceed validly, the user is returned to the view to fix them.
4. For a transition with validation enabled, Web Flow executes **model validation** using the configured validator or validation mechanism.
5. If binding/validation errors remain to be fixed, the flow keeps the user on the form screen and displays the messages.
6. When the data is valid, state-transition actions execute along the transition, and the flow moves to the target `view-state`, `action-state`, `subflow-state`, or `end-state`.

```mermaid
flowchart TD
    A["view-state: deliveryForm<br/>user submits event next"] --> B{"Does transition bind?"}
    B -->|Yes| C["Bind request into model<br/>convert String → Java types"]
    B -->|No| G
    C --> D{"Binding error?"}
    D -->|Yes| H["Record errors in message context<br/>re-render form"]
    D -->|No| G{"Does transition validate?"}
    G -->|Yes| E["Run model validation"]
    G -->|No| F["Execute valid transition"]
    E --> I{"Validation errors?"}
    I -->|Yes| H
    I -->|No| F
    F --> J["Target state<br/>review / action / subflow / end"]
```

The diagram illustrates the **standard conceptual processing path**. Internal details and hook ordering may vary depending on the version and binding, transition, and validation configuration. The core principle is: **for a normal forward step, the model must be validated after the new data has been bound**, before allowing transitions into business processing that depends on that data.

### Why not validate the model before binding?

Suppose the model previously held `quantity = 2`. The user edits the field to `quantity = -5` and clicks **Continue**. If validation ran before binding, the validator would see the old value `2`, report valid, and ignore the new input. After binding, the model holds `-5`; only then does validation detect that the quantity cannot be negative.

Conversely, when the user enters `quantity = abc`, converting the string `abc` to `Integer` fails. This is a **conversion/binding error**; you should not assume the model always holds a valid numeric value so a validator can compare it without checking for `null`.

## 2. Distinguishing conversion, binding, validation, and business rules

| Step | Question to answer | Example | Appropriate behavior |
| --- | --- | --- | --- |
| Conversion | Can the input string be converted to the target Java type? | `"abc" → Integer` | Record a conversion error and ask for re-entry |
| Binding | Is the field allowed and successfully assigned to the model property? | `quantity` has a setter and is in the binder | Update the model or report a binding error |
| Field validation | Does the typed value satisfy the field's constraints? | `quantity > 0` | Keep on the form if not satisfied |
| Cross-field validation | Are the fields consistent with each other? | Express delivery only allows up to 10 items | Attach the error to the related field or the whole form |
| Business validation | Does the system state allow the operation? | Sufficient inventory, address within service area | Check in the appropriate service/action |

**Do not use validation to replace conversion.** A string that cannot be parsed as a number must be handled during the conversion step; a negative integer may convert successfully yet still be rejected by the validator.

**Do not treat valid binding as a valid transaction.** A form with `quantity = 3` may pass format and positive-number checks while the warehouse only has two items left. Inventory checks should be verified in the business layer, especially when data can change between requests.

## 3. Example of a view-state with a model and binder

Create a model for the delivery form:

```java
package com.example.checkout;

import java.io.Serializable;

public class DeliveryForm implements Serializable {
    private Integer quantity;
    private String addressLine;
    private String deliveryMethod;

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }

    public String getAddressLine() {
        return addressLine;
    }

    public void setAddressLine(String addressLine) {
        this.addressLine = addressLine;
    }

    public String getDeliveryMethod() {
        return deliveryMethod;
    }

    public void setDeliveryMethod(String deliveryMethod) {
        this.deliveryMethod = deliveryMethod;
    }
}
```

Define a partial flow XML:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="deliveryForm"
         class="com.example.checkout.DeliveryForm" />

    <view-state id="enterDelivery"
                view="checkout/delivery"
                model="deliveryForm">
        <binder>
            <binding property="quantity" required="true" />
            <binding property="addressLine" required="true" />
            <binding property="deliveryMethod" required="true" />
        </binder>

        <transition on="next" to="reviewDelivery" />

        <transition on="back" to="cart"
                    bind="false" validate="false" />

        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="cart" view="checkout/cart">
        <transition on="delivery" to="enterDelivery" />
    </view-state>

    <view-state id="reviewDelivery" view="checkout/review">
        <transition on="edit" to="enterDelivery" />
        <transition on="confirm" to="submitOrder" />
    </view-state>

    <action-state id="submitOrder">
        <evaluate expression="orderAction.submit(flowScope.deliveryForm)" />
        <transition on="success" to="completed" />
        <transition on="outOfStock" to="reviewDelivery" />
        <transition on="failed" to="submitError" />
    </action-state>

    <view-state id="submitError" view="checkout/error">
        <transition on="retry" to="submitOrder" />
        <transition on="back" to="reviewDelivery" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

In the example, the `next` event uses the default binding and validation of the `view-state`. When the user enters an invalid `quantity`, they stay on `enterDelivery` to fix it. The `back` and `cancel` events are navigation choices, so they are configured to skip both binding and validation.

The classes, views, and business beans in the example are illustrative components required in the application. The event names returned by `orderAction.submit` must match the transitions; Java exceptions do not automatically become a `failed` event.

### The nature of `<binder>`

`<binder>` restricts which properties the user is allowed to update from the form; only `quantity`, `addressLine`, and `deliveryMethod` are declared. If the model has internal properties such as `price`, `approved`, or `paymentStatus`, they should not be exposed for arbitrary overwriting from the request. `required="true"` describes a binding requirement, yet separate validation rules for content are still needed, such as whitespace-only strings or address length limits.

## 4. Writing a validator after the model has been bound

Spring Web Flow supports integrating Spring's validation mechanism and validator conventions depending on the version. One way to express validation rules is by using `org.springframework.validation.Validator`:

```java
package com.example.checkout;

import org.springframework.stereotype.Component;
import org.springframework.validation.Errors;
import org.springframework.validation.Validator;

@Component("deliveryFormValidator")
public class DeliveryFormValidator implements Validator {

    @Override
    public boolean supports(Class<?> type) {
        return DeliveryForm.class.isAssignableFrom(type);
    }

    @Override
    public void validate(Object target, Errors errors) {
        DeliveryForm form = (DeliveryForm) target;

        if (form.getQuantity() == null) {
            errors.rejectValue("quantity", "delivery.quantity.required",
                "Quantity is required.");
        } else if (form.getQuantity() <= 0) {
            errors.rejectValue("quantity", "delivery.quantity.positive",
                "Quantity must be greater than 0.");
        }

        String address = form.getAddressLine();
        if (address == null || address.trim().isEmpty()) {
            errors.rejectValue("addressLine", "delivery.address.required",
                "Delivery address is required.");
        }

        String method = form.getDeliveryMethod();
        if (!"STANDARD".equals(method) && !"EXPRESS".equals(method)) {
            errors.rejectValue("deliveryMethod", "delivery.method.invalid",
                "Invalid delivery method.");
        }

        // Example of checking consistency across two fields.
        if ("EXPRESS".equals(method)
                && form.getQuantity() != null
                && form.getQuantity() > 10) {
            errors.rejectValue("quantity", "delivery.express.limit",
                "Express delivery supports up to 10 items.");
        }
    }
}
```

The name `deliveryFormValidator` illustrates the convention of naming a validator after the model name. **You must configure or verify that Web Flow actually finds this validator** for the version you are using; simply placing a class on the classpath does not guarantee the bean will be invoked. In a specific configuration, you may use a Spring validator, a convention-based validation method, or Bean Validation if the corresponding infrastructure is set up.

The key point of the example is that **the validator receives a typed model object**, so `quantity` is an `Integer`. The validator can check the positive-number rule, non-empty address, and the dependency between `quantity` and `deliveryMethod`. When conversion fails, validator code must tolerate `null` values or unbound fields; reporting the conversion error itself remains the binder's responsibility.

### Field validation and cross-field validation

The constraint `quantity > 0` is **field validation**. The constraint "`deliveryMethod == EXPRESS` implies `quantity <= 10`" is **cross-field validation** because it depends on two fields simultaneously. Both can run when the user clicks `next`, but the result should be attached to the right field so the UI displays clear messages.

When you need to check external system conditions, such as real inventory, call a service in an appropriate step after the form is valid; do not turn every keystroke by the user into an inventory query or database write.

## 5. Bean Validation and choosing a validation mechanism

A Java model can also describe constraints with Bean Validation annotations, such as `@NotNull` or `@Min(1)`:

```java
// Illustrative syntax; import from javax.validation or
// jakarta.validation depending on your Spring and Bean Validation versions.
public class DeliveryForm {

    @NotNull
    @Min(1)
    private Integer quantity;

    @NotBlank
    private String addressLine;

    // Standard getters and setters.
}
```

Annotations keep basic constraints close to the model, but **only take effect when a Bean Validation provider and validation integration are configured and enabled**. Do not assume adding annotations alone is enough for every Web Flow transition to check them automatically. Depending on the application version, `javax.validation.*` and `jakarta.validation.*` are also two distinct package ecosystems; check compatibility before adding the code to your project.

| Validation approach | Strengths | When to be cautious |
| --- | --- | --- |
| Spring `Validator` | Easy to write multi-field checks and structured error codes | Ensure Web Flow actually invokes the right bean |
| Bean Validation annotations | Reusable simple constraints, validation groups | Provider, package, and integration must be compatible |
| Web Flow convention-based validation method | Ties validation logic to the model or validator object per flow mechanism | Method name and signature depend on the supported API |
| Business service | Checks inventory, access permissions, transaction state | Does not replace form binding and validation |

There is no need to enable every mechanism for the same condition. If a constraint lives both in an annotation and in a Spring Validator, the user may receive **two error messages** for the same field.

## 6. When an event should not trigger validation

Not every transition expresses an intent to accept the entered input:

| Event | User intent | Binding | Validation | Reason |
| --- | --- | --- | --- | --- |
| `next` | Save information and continue | Yes | Yes | The next step must receive valid data |
| `saveDraft` | Save an incomplete draft | Depends on requirements | May check only a minimal rule set | Do not force the user to complete every field |
| `back` | Return to the previous step | Usually no | Usually no | Incomplete data should not block navigation |
| `cancel` | Cancel the journey | No | No | No reason to validate the form before cancelling |
| `confirm` | Confirm a business action | Depends on current state | Yes if the state holds a form needing checks | Prevent the action from processing invalid data |

In the XML above:

```xml
<transition on="next" to="reviewDelivery" />
<transition on="back" to="cart"
            bind="false" validate="false" />
<transition on="cancel" to="cancelled"
            bind="false" validate="false" />
```

**`bind="false"` and `validate="false"` solve two different problems.** Skipping validation while still binding can still trigger conversion errors or update the model from an incomplete form. If the goal is to go back or cancel without processing new input, disabling both is usually clearer.

Conversely, `validate="false"` on a transition leading to a data-writing step can cause the service to receive an incomplete or invalid form. Use it only after confirming an equivalent validation mechanism exists or that the business process truly allows incomplete data.

## 7. Execution paths when binding or validation fails

### Case A: invalid data type

The user submits `quantity=abc`. The `DeliveryForm.quantity` property is `Integer`, so the conversion infrastructure cannot produce a valid value from this string. Binding records an error attached to `quantity`; the flow must continue displaying `enterDelivery` for correction. The validator should not infer `abc` as 0 or replace it with a fake valid value.

### Case B: conversion succeeds but value is invalid

The user submits `quantity=-2`. Binding can produce `Integer(-2)`, and then the validator detects that the quantity must be greater than 0. Attaching the error to the `quantity` field helps the template display exactly where to fix it.

### Case C: individual fields valid, combination invalid

The user submits `quantity=15` and `deliveryMethod=EXPRESS`. Both fields convert fine; the rule that express delivery supports at most 10 items is violated. The validator reports a cross-field error, so `reviewDelivery` is not opened yet.

### Case D: passed the form but failed in the service

The user submits a valid `quantity=3`. At `submitOrder`, the service detects insufficient stock and the action returns the `outOfStock` event. This error occurs **after form validation**, due to business data changes. The flow can return to `reviewDelivery` with an out-of-stock message or transition to a cart-adjustment screen.

```mermaid
flowchart LR
    A["enterDelivery<br/>form binding"] -->|"quantity fails to parse"| B["Binding error<br/>re-display enterDelivery"]
    A -->|"quantity = -2"| C["Validation error<br/>re-display enterDelivery"]
    A -->|"form is valid"| D["reviewDelivery"]
    D -->|confirm| E["submitOrder<br/>check inventory"]
    E -->|"success"| F["completed"]
    E -->|"outOfStock"| D
```

**A validation error is not an auto-generated business event.** Returning to the view on a binding/validation error happens inside the form-handling cycle of `view-state`; do not assume the framework creates an `on="validationError"` transition without dedicated configuration.

## 8. Message context and displaying messages

Spring Web Flow uses Spring Binding's messaging infrastructure, typically via **`MessageContext`**, to record messages associated with the form or flow. Validators and binders can supply the details that the view uses to display errors.

Illustrative example using Web Flow's message API when the application implements validation via `ValidationContext`:

```java
import org.springframework.binding.message.MessageBuilder;
import org.springframework.binding.validation.ValidationContext;

public void validateDeliveryForm(
        DeliveryForm form, ValidationContext context) {

    if (form.getQuantity() == null || form.getQuantity() <= 0) {
        context.getMessageContext().addMessage(
            new MessageBuilder()
                .error()
                .source("quantity")
                .code("delivery.quantity.positive")
                .defaultText("Quantity must be greater than 0.")
                .build());
    }
}
```

This is an example of a **validation method body** using the Spring Binding API; how the method is registered/named for Web Flow to call must follow the conventions of your chosen version and validation model. Do not use both this snippet and the Spring `Validator` from the previous section for the exact same error without a clear reason.

When displaying errors, make sure to:

- **Specify the field**: attach the error to `quantity`, `addressLine`, or a form-level message when it does not belong to a specific field.
- **Preserve the user's input**: if a field fails conversion, the form should still show the invalid value so the user can edit it; verify how the view/binder preserves rejected values.
- **Translatable messages**: use message codes like `delivery.quantity.positive` with a language bundle instead of hard-coding all text in the view.
- **Do not expose technical details**: do not display stack traces, class names, or internal exceptions in the UI.
- **Distinguish form errors from service errors**: a message like "Quantity must be greater than 0" differs from "Only 2 items left in stock".

If the user clicks **Back** and then continues again, check the lifecycle of the message context and model data. Messages from a previous submission should not linger once the value has been corrected and re-validation succeeds.

## 9. Validation when transitioning between view-state, action-state, and subflow

Validation timing should be decided at **state boundaries**:

**Before leaving a form.** If the `next` transition leads from `enterDelivery` to `reviewDelivery`, validate the fields the user just entered. Validating here ensures the confirmation screen does not show invalid data.

**Before executing side-effecting business logic.** If the `confirm` transition leads to an `action-state` that creates an order, the data should already be valid from the form step; the service must still check invariants and access permissions, especially when data can change or spans multiple requests.

**When entering a subflow.** The parent flow should pass typed data that satisfies the subflow's input contract. The subflow may have its own validation for the forms it manages. Do not assume form validation in the parent flow automatically covers every new condition arising inside the subflow.

**When returning to a completed step.** If the user edits the address after fees were calculated, dependent data such as shipping fees or warehouse selection may need to be **recalculated**. Successful binding and validation for the new address does not mean totals computed from the old address are still valid.

Therefore, responsibilities should be divided as follows:

| Component | Responsibility |
| --- | --- |
| Spring MVC + Web Flow adapter | Receive HTTP requests, dispatch to flow execution, and render views |
| `view-state` + binder | Define the model, bindable fields, and user events |
| Form validator | Validate bound data and create error messages |
| Flow transition | Decide the next state when transition conditions are met |
| `action-state` / service | Execute business logic, verify system conditions, and return business events |
| `subflow-state` | Delegate to a sub-process with its own input/output contract and validation |

Do not let a controller manually compare button names, parse fields, and return views for each step when Web Flow is managing the journey. The flow definition should be where readers see the main paths and error-recovery paths.

## 10. Scope, form data, and session requirements

A model declared with `<var name="deliveryForm" ... />` belongs to flow scope; bound data remains available to later states under `flowScope.deliveryForm`. This is a major difference from isolated form handling: the flow retains data needed across multiple steps, allowing the user to go back, edit, and continue.

| Scope | Common purpose | Validation considerations |
| --- | --- | --- |
| `requestScope` | Temporary data for a single request | Do not expect temporary fields to exist on the next submission |
| `viewScope` | State specific to the current screen | May be lost on leaving the view, depending on view-state lifecycle |
| `flowScope` | Model shared across flow steps | Be careful when edits make dependent results stale |
| `flashScope` | Short-lived messages for a single related render | Suitable for cross-screen messages if configuration supports it |
| `conversationScope` | Data shared across the conversation/subflow scope | Do not store sensitive data or large objects unless necessary |

**Scope does not replace validation.** An object present in `flowScope` does not prove it still meets current constraints; the user may have edited a field, or system data may have changed after earlier validation passed.

If the application supports restoring flows across multiple requests, the model must be compatible with the flow execution storage and restoration mechanism. Depending on the `FlowExecutionRepository` and deployment setup, keeping non-serializable or oversized objects in the flow can cause errors or increase session storage overhead.

## 11. Testing validation timing and transition behavior

Testing should include **unit tests for the validator** and **integration tests for the flow**. Checking only that the validator returns an error for `quantity=-2` is not enough: you must verify the user does not advance to `reviewDelivery` after submitting invalid input.

### Validator unit test

A test using Spring `Errors`:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.validation.BeanPropertyBindingResult;
import org.springframework.validation.Errors;

class DeliveryFormValidatorTest {

    @Test
    void invalidQuantityBlocksForm() {
        DeliveryForm form = new DeliveryForm();
        form.setQuantity(-2);
        form.setAddressLine("12 Nguyen Hue");
        form.setDeliveryMethod("STANDARD");

        Errors errors = new BeanPropertyBindingResult(form, "deliveryForm");
        new DeliveryFormValidator().validate(form, errors);

        assertTrue(errors.hasFieldErrors("quantity"));
    }
}
```

This test verifies the field validation rule; it does **not** prove Web Flow discovered the validator bean or runs validation at the right time.

### Flow integration testing

Using Spring Web Flow's testing support or your project's MVC/Web Flow integration tests, start the flow, send the `next` event and form parameters, then assert the active state, message context, and how many times the service was called.

| Input / event | Outcome to verify |
| --- | --- |
| `next`, `quantity=3`, valid fields | Reaches `reviewDelivery` |
| `next`, `quantity=-2` | Remains at `enterDelivery`, has `quantity` error |
| `next`, `quantity=abc` | Remains at `enterDelivery`, has binding/conversion error; order service not called |
| `next`, `quantity=15`, `deliveryMethod=EXPRESS` | Remains at `enterDelivery`, has cross-field error |
| `next`, missing `addressLine` | Remains at `enterDelivery`, has message requiring address |
| `back` with invalid form | Goes to `cart`, not blocked by form validation |
| `cancel` with unparseable field value | Goes to `cancelled` if configured to skip binding/validation as in the example |
| `confirm` from `reviewDelivery` with valid data | Calls `orderAction.submit` once per flow |
| `confirm` when stock changes | Service returns appropriate event; flow reaches out-of-stock handling state |
| Return to edit form and resubmit | Validation runs on **new values** and dependent totals are recalculated if needed |

One especially important case: if `next` reaches `reviewDelivery` with **no error message even when the form has a negative value**, check whether the validator is actually wired into the flow. If the validator was invoked yet the flow still changed state, check how errors are added to the message context and how transitions are configured. Do not rely solely on log lines confirming the validator method ran.

## 12. Common mistakes and how to fix them

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Validating the model before binding new request values | Validates stale data, misses new values | Use the view-state binding-then-validation lifecycle |
| Assuming a received `Integer` is always valid | `-2` still slips through | Check business constraints after conversion |
| Writing a validator without registering/integrating it | Flow advances even when the form is invalid | Check validator discovery and write integration tests |
| Failing to distinguish conversion errors from validation errors | Vague messages or validator mishandles `null` | Design messages by error type and guard against missing values |
| Enabling validation on the `cancel` button | Cannot cancel while form has errors | Use `bind="false" validate="false"` when appropriate |
| Disabling validation on a data-writing button | Action can receive an invalid model | Keep validation or enforce an equivalent check |
| Validating only in the UI, skipping the service | Data may change or be modified outside the flow | Service enforces invariants and access control |
| Binding entire entities directly from requests | Users can overwrite internal properties | Use a dedicated form model and whitelist fields in the binder |
| Leaving stale errors after correction | Users see messages that no longer apply | Check message context lifecycle and test resubmission |
| Ignoring retries and duplicate requests | Write operations may execute twice | Service uses transactions, idempotency keys, or duplicate-submission guards |

## 13. Hands-on exercise: validating delivery before order creation

Build a small three-step flow: `enterDelivery`, `reviewDelivery`, and `submitOrder`. The model has `quantity`, `addressLine`, and `deliveryMethod`. Exercise requirements:

1. Allow the `next` event to move to the confirmation screen only when `quantity` is a positive integer, the address is non-empty, and `deliveryMethod` is `STANDARD` or `EXPRESS`.
2. If `EXPRESS` is selected with a quantity greater than 10, show the error directly on `enterDelivery`.
3. Allow `back` and `cancel` to work even when the user has entered invalid data.
4. In `submitOrder`, simulate a service that occasionally returns the `outOfStock` event; confirm this is a business error after form validation.
5. Write tests for both `quantity=abc` (conversion error) and `quantity=-2` (validation error); compare the state after submission.
6. Return to `enterDelivery`, edit the data, and confirm the validator runs on the new values rather than using stale validation results.

If all six scenarios work properly, you have verified the most important boundary of validation in Web Flow: **receive request → bind and convert types → validate model → decide whether to execute the transition and subsequent business logic**.

In a multi-step Spring Web Flow journey, properly timed validation keeps the form active when data fails requirements while protecting `action-state`s and `subflow`s from invalid input. Coordinating the binder, validator, message context, and clear transitions makes success, error-correction, and recovery paths traceable and testable without scattering navigation logic across multiple controllers.
