# Testing Binding, Conversion, and Validation from Form Data

In **Spring Web Flow**, an input screen is part of a journey made up of multiple **states, events, transitions, and subflows**. Users can enter shipping details in a `view-state`, click **Continue** to review the order, and then confirm so the system invokes an `action-state` to execute business logic. For the journey to be safe, HTTP data must be **bound** to the right model, **converted** to appropriate Java types, and **validated** before being allowed to advance to the next step.

This lesson belongs to the **Integration Testing** chapter and focuses on **testing binding, conversion, and validation from form data across the real HTTP chain**, rather than merely calling a validator or converter directly. The goal is to prove that Spring MVC routes requests into the right flow execution, user data reaches the Web Flow binder, errors are returned to the right screen, and business actions do not run when the form is invalid.

Examples use **Spring Web Flow 2.x** and Spring MVC configuration style. Check API compatibility, dependencies, Spring versions, JSP/Thymeleaf setup, and actual validator wiring before adopting snippets directly in a project.

## 1. Why Integration Tests Are Needed Instead of Just Unit Tests

A unit test can verify that `Integer.valueOf("3")` succeeds, or that `OrderFormValidator` rejects negative quantities. However, those two results **do not prove**:

- The HTTP form sends the exact property names and Web Flow event names.
- `FlowHandlerMapping` and `FlowHandlerAdapter` route the request to **the active execution**, rather than starting a new flow.
- The Web Flow binder only updates permitted fields.
- The conversion service used inside **Web Flow** actually knows how to convert request values to Java types.
- The validator is wired and invoked at the right moment.
- Binding or validation failures **block transitions** to the business processing step.
- Error messages and user-entered values appear on the right view.
- Subsequent requests preserve the session, execution key, and model properly.

This is the difference between testing **a single function** and testing **the full pipeline of data and navigation**.

| Testing Level | What It Proves Well | What It Does Not Prove |
| --- | --- | --- |
| Converter unit test | Type conversion works for given inputs | Web Flow actually uses that converter |
| Validator unit test | An invalid model is flagged properly | The validator triggers on event submission |
| Flow-execution test | Engine handles events, binding, validation, and states in test context | HTTP routing, form actions, cookies/sessions, real template rendering |
| MockMvc + Web Flow | Spring MVC mapping/adapter, request parameters, session, selected response/view | JSP engine and real browser behavior may not execute fully |
| Servlet-container/browser test | HTML forms, cookies, redirects, CSRF, templates, real request chain | Does not replace fine-grained branch tests at the engine layer |

Use **unit tests** for numerous data variations, **flow-execution tests** for state transitions, and **a focused set of HTTP integration tests** to prove the layers work together.

## 2. Form Processing Pipeline in a view-state

Suppose the `checkout` flow is in the `enterOrder` state, with model `orderForm` and a `next` transition to `reviewOrder`. The user submits the form:

```http
POST /checkout?execution=<framework-issued-key>
Content-Type: application/x-www-form-urlencoded

quantity=3&addressLine=12+Nguyen+Hue&deliveryMethod=STANDARD&_eventId_next=
```

Responsibility model:

```mermaid
flowchart TD
    A["Browser POST<br/>event + form fields + execution key"] --> B["Spring MVC<br/>FlowHandlerMapping / FlowHandlerAdapter"]
    B --> C["FlowExecutor<br/>resume active execution"]
    C --> D{"Does transition allow binding?"}
    D -->|Yes| E["Binder reads allowed fields<br/>converts to Java types"]
    D -->|No| I["Select allowed navigation path"]
    E --> F{"Binding/conversion error?"}
    F -->|Yes| J["Record errors, re-render form"]
    F -->|No| G{"Does transition require validation?"}
    G -->|Yes| H["Validator checks model"]
    G -->|No| I
    H -->|"Has errors"| J
    H -->|"Valid"| I
    I --> K["Transition to reviewOrder<br/>or target state"]
```

This is a **logical diagram of the typical submit path**. Internal lifecycle details, callback timing, and error behavior can depend on version, validator, and transition configuration. In particular, do not assume every conversion error prevents every validator from running; tests should focus on **user-visible outcomes** and **transitions not bypassing checks**.

Across the chain, there are four distinct concepts:

| Concept | Question | Example |
| --- | --- | --- |
| **Event** | What does the user want to do? | `_eventId_next` → `next` |
| **Binding** | Should this field be assigned onto the model? | Assign `quantity`, forbid modifying `approved` |
| **Conversion** | Can the HTTP string convert to a Java type? | `"3"` → `Integer(3)` |
| **Validation** | Does the data satisfy business/input rules? | Quantity must be greater than 0 |

## 3. Sample Form Model and Validation Rules

Use a model separate from database entities:

```java
package com.example.checkout;

import java.io.Serializable;

public class OrderForm implements Serializable {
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

Example rules:

1. `quantity` must be a positive integer.
2. `addressLine` cannot be `null`, empty, or whitespace only.
3. `deliveryMethod` must be `STANDARD` or `EXPRESS`.
4. Express delivery (`EXPRESS`) does not allow quantity greater than 10.

The last constraint is **cross-field validation** because it compares two fields. Whether actual stock is sufficient is a **business rule** depending on changing service data, not merely form validation.

### Illustrative Spring Validator

```java
package com.example.checkout;

import org.springframework.stereotype.Component;
import org.springframework.validation.Errors;
import org.springframework.validation.Validator;

@Component("orderFormValidator")
public class OrderFormValidator implements Validator {

    @Override
    public boolean supports(Class<?> type) {
        return OrderForm.class.isAssignableFrom(type);
    }

    @Override
    public void validate(Object target, Errors errors) {
        OrderForm form = (OrderForm) target;

        if (form.getQuantity() == null) {
            errors.rejectValue("quantity", "order.quantity.required",
                "Quantity is required.");
        } else if (form.getQuantity() <= 0) {
            errors.rejectValue("quantity", "order.quantity.positive",
                "Quantity must be greater than 0.");
        }

        String address = form.getAddressLine();
        if (address == null || address.trim().isEmpty()) {
            errors.rejectValue("addressLine", "order.address.required",
                "Shipping address is required.");
        }

        String method = form.getDeliveryMethod();
        if (!"STANDARD".equals(method) && !"EXPRESS".equals(method)) {
            errors.rejectValue("deliveryMethod", "order.method.invalid",
                "Invalid delivery method.");
        }

        if ("EXPRESS".equals(method)
                && form.getQuantity() != null
                && form.getQuantity() > 10) {
            errors.rejectValue("quantity", "order.express.limit",
                "Express delivery supports at most 10 items.");
        }
    }
}
```

The bean name `orderFormValidator` follows the convention matching the `orderForm` model. **Annotating `@Component` alone does not prove Web Flow is calling that validator**: you must ensure the validator discovery/registration mechanism matches your Web Flow version, Spring context, and validation setup. Integration tests must prove this by submitting invalid data and confirming the flow does not transition.

Inside the validator, check for `null` before comparing quantity. When `quantity=abc` fails conversion to `Integer`, the model may not receive a new value; never assume a valid `Integer` is always present for comparison.

## 4. Flow Definition to Test the Entire Path

A concise `checkout.xml` definition:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="orderForm" class="com.example.checkout.OrderForm" />

    <view-state id="enterOrder"
                view="checkout/order"
                model="orderForm">
        <binder>
            <binding property="quantity" required="true" />
            <binding property="addressLine" required="true" />
            <binding property="deliveryMethod" required="true" />
        </binder>

        <transition on="next" to="reviewOrder" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="edit" to="enterOrder" />
        <transition on="confirm" to="placeOrder" />
    </view-state>

    <action-state id="placeOrder">
        <evaluate expression="checkoutAction.place(flowScope.orderForm)" />
        <transition on="placed" to="completed" />
        <transition on="outOfStock" to="stockProblem" />
    </action-state>

    <view-state id="stockProblem" view="checkout/out-of-stock">
        <transition on="edit" to="enterOrder" />
    </view-state>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" />
</flow>
```

`OrderForm`, `checkoutAction`, the validator, views, and error handling are provided by the application. For instance, `checkoutAction.place` must return `placed` or `outOfStock` per contract; if it throws an exception, that exception does not automatically become an `outOfStock` event.

Tests should distinguish two paths:

**Valid form path:**

```text
enterOrder
  -- POST next, quantity=3, non-empty addressLine,
     deliveryMethod=STANDARD -->
reviewOrder
  -- POST confirm -->
placeOrder
  -- event placed -->
completed
```

**Invalid form data path:**

```text
enterOrder
  -- POST next, quantity=abc -->
binding/conversion error
  → stays on enterOrder, displays error, checkoutAction.place not called

enterOrder
  -- POST next, quantity=-3 -->
validation error
  → stays on enterOrder, displays error, does not reach reviewOrder
```

## 5. Testing That the Binder Only Accepts Permitted Fields

`<binder>` in a `view-state` declares the list of properties a request may bind onto the model:

```xml
<binder>
    <binding property="quantity" required="true" />
    <binding property="addressLine" required="true" />
    <binding property="deliveryMethod" required="true" />
</binder>
```

Suppose the domain has a server-controlled property `approved` or `unitPrice`. The client extra-submits:

```text
quantity=3
addressLine=12 Nguyen Hue
deliveryMethod=STANDARD
approved=true
unitPrice=0
_eventId_next=
```

Tests must confirm **undeclared properties are not updated from HTTP**. Exact binder behavior for unlisted parameters (ignoring or recording an error) should be verified according to configuration and version; do not lock tests to a single HTTP status when the goal is preventing mass assignment.

**Never use a JPA entity directly as a form model if it contains sensitive fields that must not be bound.** A dedicated DTO containing only permitted input fields, combined with binder whitelisting and service-layer authorization checks, builds defense in depth.

### Required Field Does Not Mean Valid Value

`required="true"` expresses a property binding requirement, not content validation. The string `"   "` may bind successfully as a string yet still be rejected by the validator as a blank address. The string `"abc"` for an `Integer` triggers a conversion error before any numeric value exists to check the `> 0` rule.

In tests, separate at least three scenarios:

| Input | What to Verify |
| --- | --- |
| Omit `quantity` completely | Missing input/binding error reported per configuration |
| `quantity=abc` | Type conversion error reported |
| `quantity=-3` | Validation error reported after successful type conversion |

## 6. Conversion from Form Strings to Java Types

HTML form data arrives as **strings**. If the model declares `Integer quantity`, `String → Integer` conversion is needed. If the model declares `LocalDate deliveryDate`, ensure date conversion matches the user-submitted format. Types like `BigDecimal`, enums, UUIDs, or domain value objects may also require appropriate conversion rules.

| HTTP Parameter | Target Type | Outcome | Common Pitfall |
| --- | --- | --- | --- |
| `quantity=3` | `Integer` | `Integer(3)` | None |
| `quantity=abc` | `Integer` | Cannot convert | Invalid integer format |
| `quantity=2.5` | `Integer` | Usually conversion error | Contains decimal part |
| `deliveryDate=2026-12-25` | `LocalDate` | Depends on converter/formatter | No date support or format mismatch |
| `amount=1250.50` | `BigDecimal` | Depends on numeric/locale rules | Unexpected decimal separator |
| `deliveryMethod=EXPRESS` | App enum | Converts to enum if supported | Value mismatches enum or casing/format differs |

In Web Flow versions using **Spring Binding**, distinguish two interfaces:

- `org.springframework.binding.convert.service.ConversionService` from Spring Binding/Web Flow.
- `org.springframework.core.convert.ConversionService` from Spring Core, commonly used with Spring MVC binding/formatting infrastructure.

They are **not automatically the same interface**. Registering a formatter or converter for Spring MVC does not guarantee Web Flow uses that converter inside a `view-state`. Check `FlowBuilderServices`, the appropriate `ConversionService`, and the integration mechanism of your running version.

### Date Fields and Locale

Suppose a user enters a date as `25/12/2026`. If the converter only accepts ISO-8601 `2026-12-25`, the input fails even though it is a valid calendar date. Integration tests should include:

1. A date matching the format required by the UI.
2. A date in the wrong format.
3. A nonexistent calendar date (`31/02/2026`).
4. Supported locales, if the system accepts multiple display formats.

Never silently coerce an invalid date string to today or an invalid money amount to `0`. Users need to see rejected values to correct them, and services must receive typed, validated data.

## 7. Validation After Conversion: Checking Navigation Outcomes Too

Once conversion succeeds, the validator checks individual fields and cross-field relationships:

| Bound Data | Rule | Expected Outcome |
| --- | --- | --- |
| `quantity=3`, `STANDARD`, valid address | Valid | `next` transition advances to `reviewOrder` |
| `quantity=-3` | Quantity must be positive | Stays on `enterOrder`, error on `quantity` |
| `addressLine="   "` | Must not be whitespace only | Stays on `enterOrder`, error on `addressLine` |
| `deliveryMethod=OTHER` | Accepts only `STANDARD`/`EXPRESS` | Stays on `enterOrder`, error on `deliveryMethod` |
| `quantity=15` and `EXPRESS` | Express max 10 items | Stays on `enterOrder`, cross-field error |

**The validator must be triggered during flow execution**, not merely invoked in a unit test. A common configuration bug is that `OrderFormValidator` unit tests pass, yet submitting `quantity=-3` still advances to `reviewOrder` because the flow cannot find or never invokes the validator.

If the project uses **Bean Validation** (`@NotNull`, `@Min`, `@NotBlank`), a Bean Validation provider and integration wiring must be enabled. Depending on the Spring generation, annotation packages may be `javax.validation.*` or `jakarta.validation.*`; never mix both dependency families and assume all annotations will execute.

### Avoiding Duplicate Messages

A constraint like `quantity > 0` might be written in both a Spring `Validator` and Bean Validation. If both run uncoordinated, the user may receive two messages for the same error. Integration tests should check **error codes, bound fields, and the expected message count**.

## 8. `next`, `back`, `cancel` Events and Binding/Validation Policies

Not every transition expresses intent to accept the current form. For `next`, bind/validate before moving to confirmation. For `cancel`, users usually should not be forced to fix data just to abandon the journey.

```xml
<transition on="next" to="reviewOrder" />

<transition on="cancel" to="cancelled"
            bind="false" validate="false" />
```

Comparison:

| Event | Purpose | Binding | Validation | What to Test |
| --- | --- | --- | --- | --- |
| `next` | Accept data and advance | Yes | Yes | Invalid form cannot change state |
| `back` | Return to previous step | Depends on domain | Usually optional | Not stuck due to incomplete form |
| `cancel` | Abandon journey | Usually no | Usually no | Can cancel even with unparseable fields |
| `saveDraft` | Save draft | Maybe | Custom rules | Does not require every field complete |
| `confirm` | Confirm transaction | Depends on form state | Guards all remaining conditions | Action never runs with insufficient data |

**`bind="false"` and `validate="false"` are not equivalent.** If you disable validation while keeping binding enabled, the converter can still fail when a user submits `quantity=abc`. When the intent is to cancel and discard incomplete edits, usually disable both binding and validation.

Never disable validation on an order-submission transition just to make tests "green." Once past the form step, the service layer must still enforce permissions, transaction invariants, and real-time data checks.

## 9. JSP Forms: Field Names, Events, and Execution URL

With `checkout/order` resolved to a JSP, the form might look like:

```jsp
<form method="post" action="${flowExecutionUrl}">
    <label for="quantity">Quantity</label>
    <input id="quantity" name="quantity" type="text" />

    <label for="addressLine">Address</label>
    <input id="addressLine" name="addressLine" type="text" />

    <label for="deliveryMethod">Delivery</label>
    <select id="deliveryMethod" name="deliveryMethod">
        <option value="STANDARD">Standard</option>
        <option value="EXPRESS">Express</option>
    </select>

    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

In practice, use the appropriate form tags/view technology to **render error messages and retain rejected values**. The HTML snippet above clarifies field names, events, and the submit URL. `flowExecutionUrl` is the continuation URL provided by Web Flow in the rendering environment; do not replace it with a static URL when the app requires an execution key.

Common mistakes that integration tests should catch:

- HTML input uses `name="qty"` while the model/binder expects `quantity`.
- Button submits `_eventId_continue` while the XML declares `on="next"`.
- Form action points to `/checkout` **without an execution key**, causing POST not to resume the right execution.
- UI disables an input and omits a required field, while the binder still requires it.
- `<select>` sends a value outside the allowed set.
- JSP/Thymeleaf fails to render field error messages even though the binder recorded errors.

**MockMvc limitation with JSP:** MockMvc can assert handler, status, view name, and forward URL, but does not necessarily run the full JSP/Servlet engine. To verify generated HTML and rendered field values, use tests running inside a servlet container or an appropriate browser.

## 10. Spring MVC Integration: Verifying Requests Reach the Right Flow

At the web tier, Spring MVC typically uses `FlowHandlerMapping` to recognize flow URLs, `FlowHandlerAdapter` to communicate with `FlowExecutor`, and the registry to look up flow definitions.

```mermaid
flowchart LR
    A["POST /checkout<br/>_eventId_next"] --> B["DispatcherServlet"]
    B --> C["FlowHandlerMapping"]
    C --> D["FlowHandlerAdapter"]
    D --> E["FlowExecutor"]
    E --> F["enterOrder<br/>binder + validator"]
    F --> G{"Any errors?"}
    G -->|Yes| H["checkout/order<br/>render with errors"]
    G -->|No| I["reviewOrder"]
```

A test setup must load **the right `WebApplicationContext`** containing those components; creating only a mock controller that returns `checkout/order` will not exercise Web Flow binding.

Basic mapping check with MockMvc:

```java
// Assertion sketch; Spring TestContext setup and real beans
// must be supplied by the application.
MvcResult result = mvc.perform(get("/checkout")).andReturn();

assertNotNull(result.getHandler());
assertTrue(result.getHandler() instanceof FlowHandler);
```

This only confirms **initial routing**. Binding integration tests must continue POSTing to the execution's current URL/key along with request parameters, then verify state and messages.

## 11. Designing Multi-Request Integration Tests

A solid HTTP test harness manages the **session**, **execution continuation URL**, and **model data**. Do not hardcode `execution=e1s1`, as key generation depends on the repository and current state.

```text
Given:
  WebApplicationContext with flow registry, executor, mapping, adapter,
  view factory, conversion service, validator, and action bean/fake.

Request 1:
  GET /checkout
  → confirm FlowHandler handles request
  → capture session/cookie and current flow execution URL

Request 2:
  POST <current continuation URL>
  same session as Request 1
  _eventId_next=
  quantity=abc
  addressLine=12 Nguyen Hue
  deliveryMethod=STANDARD
  → confirm still on enterOrder, error on quantity
  → checkoutAction.place not called

Request 3:
  POST <current valid URL/key>
  quantity=-2, other fields valid
  → confirm validation error on quantity
  → still on enterOrder

Request 4:
  POST <current valid URL/key>
  quantity=3, other fields valid
  → confirm transition to reviewOrder
  → flowScope.orderForm.quantity = Integer(3)
```

Do not assume every request returns HTTP 200: Web Flow may issue **redirects** at certain points. Tests must follow responses appropriately to observe views or states, while keeping the session/cookie and using updated keys if the repository issues new ones.

### Sample Test Helper for HTTP Submit

The snippet below shows passing parameters and keeping the session with `MockMvc`; `resumeUrl` must be obtained from the previous response/view per the application's mechanism:

```java
// mvc, resumeUrl, and session must be initialized
// by integration test setup within a real WebApplicationContext.
MvcResult submit = mvc.perform(
        post(resumeUrl)
            .session(session)
            .param("_eventId_next", "")
            .param("quantity", "abc")
            .param("addressLine", "12 Nguyen Hue")
            .param("deliveryMethod", "STANDARD"))
    .andReturn();

// Continue asserting handler/status/redirect, view-state,
// MessageContext or rendered messages, and that the service was not called.
```

This is an **excerpt inside a test**, not a standalone Java class. Static imports for `post` come from `MockMvcRequestBuilders`. When Web Flow uses URLs containing an `execution` query parameter, pass the exact URL/parameters generated by the framework; depending on configuration, `post(resumeUrl)` may need a URI preserving query parameters and proper encoding.

## 12. Unit Testing the Validator to Isolate Rules

Although the focus is integration testing, unit tests help isolate whether a bug comes from a rule itself or how Web Flow integrates it.

```java
import static org.junit.jupiter.api.Assertions.assertFalse;
import static org.junit.jupiter.api.Assertions.assertTrue;

import org.junit.jupiter.api.Test;
import org.springframework.validation.BeanPropertyBindingResult;
import org.springframework.validation.Errors;

class OrderFormValidatorTest {

    @Test
    void negativeQuantityIsRejected() {
        OrderForm form = new OrderForm();
        form.setQuantity(-2);
        form.setAddressLine("12 Nguyen Hue");
        form.setDeliveryMethod("STANDARD");

        Errors errors =
            new BeanPropertyBindingResult(form, "orderForm");

        new OrderFormValidator().validate(form, errors);

        assertTrue(errors.hasFieldErrors("quantity"));
    }

    @Test
    void validStandardOrderHasNoValidationErrors() {
        OrderForm form = new OrderForm();
        form.setQuantity(3);
        form.setAddressLine("12 Nguyen Hue");
        form.setDeliveryMethod("STANDARD");

        Errors errors =
            new BeanPropertyBindingResult(form, "orderForm");

        new OrderFormValidator().validate(form, errors);

        assertFalse(errors.hasErrors());
    }
}
```

These two tests prove the validator works on already typed Java objects. They **do not test** `quantity=abc` conversion, do not run Web Flow's binder, and do not prove the `next` transition is blocked. Tests at the upper layers must still be added.

## 13. Integration Test Matrix to Cover

Each case below should run with a fresh flow execution or clearly controlled state. When resuming the same execution to test re-submission, track the active URL/key.

| Code | Input / Event | What Must Be Proven |
| --- | --- | --- |
| F01 | `next`, quantity=3, STANDARD, valid address | Binds `Integer(3)`, moves to `reviewOrder` |
| F02 | `next`, quantity=abc | Conversion error on `quantity`; stays on `enterOrder` |
| F03 | `next`, quantity=2.5 | Non-integer handling per active converter |
| F04 | `next`, quantity=-2 | Validation error on `quantity`; no state change |
| F05 | `next`, missing quantity entirely | Blocked by required/binding/validation |
| F06 | `next`, whitespace-only address | Error on `addressLine` |
| F07 | `next`, deliveryMethod=OTHER | Error on `deliveryMethod` |
| F08 | `next`, quantity=15 + EXPRESS | Cross-field error on `quantity` |
| F09 | `next`, quantity=10 + EXPRESS | Passes express rule if other fields are valid |
| F10 | `next`, extra `approved=true` field | Non-whitelisted field does not alter model/domain |
| F11 | `cancel`, quantity=abc | Cancels cleanly, skipping binding/validation per transition |
| F12 | Submit invalid then fix to quantity=3 | Retry uses new data; stale errors do not persist wrongly |
| F13 | `edit` from review, change 3 to 5 | Cross-step model gets 5; dependent values recalculated |
| F14 | `confirm` when inventory changes | Service returns `outOfStock`; flow moves to `stockProblem` |
| F15 | POST with stale/expired key | Handled per repository/session policy |
| F16 | POST missing CSRF token when protection enabled | Security rejects before evaluating form logic |

For every case, observe **active state or outcome**, **message code/field**, **bound values**, **status/redirect**, and **business service call count**.

### High-Value Assertions

- For `quantity=abc`, assert the error belongs to **conversion/binding**, not merely a generic error page.
- For `quantity=-2`, assert the error belongs to **validation**, not confused with a parse error.
- For failed submissions, assert the flow **stays on the input state** and `checkoutAction.place` has not executed.
- For valid submissions, assert `flowScope.orderForm.quantity` has the expected type and value.
- For non-whitelisted fields, assert **no overwriting of server-controlled properties**.
- For cancel, assert the flow ends in `cancelled` even if the form currently holds unparseable values.
- For a multi-request edit sequence, assert the state and current model update properly rather than using stale values.

## 14. Presenting and Testing Error Messages

Web Flow provides messaging infrastructure (typically via Spring Binding's `MessageContext`) to surface binding and validation errors to the view. Good error messages should:

1. Attach to a specific field such as `quantity`, `addressLine`, or `deliveryMethod`.
2. Distinguish formatting/parse errors from business constraint violations.
3. Have message codes supporting i18n (for example, `order.quantity.positive`).
4. Retain user input needing correction, including rejected values on conversion failure when supported by the view/binder.
5. Never leak stack traces, internal class names, or SQL queries.
6. Avoid displaying error messages from an earlier failed submit after the user corrects them.

Example Vietnamese message bundle:

```properties
order.quantity.required=Quantity is required.
order.quantity.positive=Quantity must be greater than 0.
order.address.required=Shipping address is required.
order.method.invalid=Invalid delivery method.
order.express.limit=Express delivery supports at most 10 items.
```

At the HTTP layer, tests verify rendered messages; at the flow-execution layer, tests can inspect the message context if supported by the API. **Web Flow's `MessageContext` must not be assumed identical to `BindingResult` in every Spring MVC configuration**; compatibility with form tags must be verified via real integration tests.

## 15. Scopes, Sessions, and Data Across Submissions

In flow XML, `<var name="orderForm" .../>` creates a flow-scoped model used across multiple states. As a result, users can:

```text
enterOrder(quantity=3)
    → reviewOrder
    → edit
    → enterOrder(quantity=5)
    → reviewOrder
    → confirm
    → placeOrder(quantity=5)
```

Tests must confirm the final confirmation uses **5**, not **3**. If a total price was computed when quantity=3, business logic must ensure it is recomputed before placing the order.

| Data | Typical Scope or Storage | What to Verify |
| --- | --- | --- |
| Multi-step form values | `flowScope` | Updated after user edits |
| Single-request temporary info | `requestScope` | Not expected to persist indefinitely |
| Screen-specific UI state | `viewScope` | Lifecycle when leaving/returning to view |
| Short-lived messages | `flashScope` or appropriate message mechanism | Stale errors do not linger too long |
| Execution key | `FlowExecutionRepository`/HTTP URL | Resumes the right execution and session |
| Inventory and payment data | Service/DB | Do not trust stale form snapshots as final truth |

A common test mistake is creating a **new session** on POST or reusing the previous request's execution key even though the current key changed. Web Flow then fails to locate the execution, making the test fail with a session error instead of testing binding. Rule this out before modifying the validator.

## 16. Difference Between Form Errors and Post-Form Business Errors

Even with `quantity=3`, a valid address, and a valid delivery method, the form passes validation while inventory might hold only two items. This is **business validation**, occurring when `checkoutAction.place` calls the business service.

```mermaid
flowchart LR
    A["enterOrder"] -->|"invalid form"| B["enterOrder + field errors"]
    A -->|"valid form"| C["reviewOrder"]
    C -->|confirm| D["placeOrder"]
    D -->|"placed"| E["completed"]
    D -->|"outOfStock"| F["stockProblem"]
    F -->|edit| A
```

Tests should cover both error categories:

- **Form error:** user fixes data directly on the form; order creation service is never called.
- **Business outcome:** form data is valid; the service checks live stock/permissions/transactions and returns an event so the flow routes accordingly.

Do not map every service exception to a `quantity` error simply because the user is placing an order. Conversely, do not route every input mistake to a "System Error" page when a field-level message can be shown.

## 17. Diagnosing Failed Integration Tests

| Symptom | Layer to Inspect | Resolution Path |
| --- | --- | --- |
| GET flow URL returns 404 | Mapping/registry | Check flow ID and `FlowHandlerMapping` config |
| Form submit starts a new flow | HTTP/session/execution key | Use active continuation URL and session |
| `quantity=abc` produces no error | Binder/conversion | Check field names, property types, Web Flow conversion service |
| `quantity=-2` still reaches review | Validation integration | Verify validator is actually invoked and transition validates |
| Valid form gets blocked | Required binding/validator | Check missing fields, whitespace, message context |
| `approved` field changed by request | Binder/DTO | Whitelist properties and avoid binding entities directly |
| Cancel button hits type conversion error | Transition config | Check both `bind="false"` and `validate="false"` |
| Right state but error missing from screen | View rendering | Check message codes, view resolver, templates, form tag integration |
| After back, model shows old values | Scope or binding | Check when `flowScope` updates and recalculate derived values |
| HTTP 403 immediately on POST | Security/CSRF | Ensure test uses the right filter chain and token |
| Validator unit test passes, integration fails | Test context/Web Flow config | Inspect bean wiring, validation lifecycle, real engine |
| Fails only on dates/numbers in another locale | Formatting/conversion | Test formats, locales, and registered converters |

### Useful Verification Sequence

```text
1. Are the URL and execution key correct?
2. Did DispatcherServlet select FlowHandlerMapping/Adapter?
3. Which view-state is the request in, and what event did it receive?
4. Which fields does the binder allow?
5. Can ConversionService convert values to the target types?
6. Is the validator executed, and on which model?
7. Are MessageContext/field errors right?
8. Is the transition blocked on error and permitted when valid?
9. Are flowScope data and post-request side effects right?
10. Do ViewResolver/templates display the result to the user?
```

Separating layers this way prevents tweaking flow logic just because an HTTP test dropped its session, or tweaking converters when the real bug is an unwired validator bean.

## 18. Practice Exercise: Testing the Full Checkout Form

Build a `checkout` flow similar to Section 4, with `OrderForm`, `OrderFormValidator`, and a fake order-creation service. The test suite should satisfy:

1. Launch the flow via a real Spring MVC URL; capture the session and active continuation URL.
2. Submit `quantity=3`, valid address, `STANDARD`; assert transition to `reviewOrder` and model holds `Integer(3)`.
3. Submit `quantity=abc`; assert conversion error on `quantity`, view remains `enterOrder`.
4. Submit `quantity=-2`; assert validation error on `quantity`, order-creation action not called.
5. Submit whitespace-only address; assert error on `addressLine`.
6. Submit `quantity=15` with `EXPRESS`; assert cross-field error; retry with `quantity=10` and confirm valid.
7. Submit extra `approved=true` or an unmapped field; assert server-controlled data is untouched.
8. Click `cancel` when `quantity=abc`; confirm clean cancellation without invoking business actions.
9. Advance to review, go back to edit quantity from 3 to 5, then confirm the service receives 5.
10. Simulate out-of-stock after valid form submission; assert flow reaches `stockProblem` rather than showing a conversion error.
11. Verify Vietnamese messages and retained invalid inputs via a real HTML rendering test.
12. Test invalid/expired keys, session/cookie handling, and CSRF when security protection is enabled.

For each test, describe **Given–When–Then** and simultaneously verify **state, errors, model, HTTP response, and service call count**. Only when all these checks pass together is there evidence that binding, conversion, and validation from form data are properly integrated with Spring Web Flow navigation.

In **Spring Web Flow**, form data must not only become valid Java objects, it must also make the flow **advance to or stay at the right state**. Integration tests connect Spring MVC, `FlowExecutor`, the binder, conversion service, validator, message context, and views into an observable pipeline. Testing valid inputs, type mismatches, rule violations, cancel/back actions, and multi-request sequences protects multi-step web journeys from defects that isolated unit tests struggle to catch.
