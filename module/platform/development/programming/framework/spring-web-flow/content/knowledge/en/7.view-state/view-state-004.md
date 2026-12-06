# Declaring Models for Display and Input in `view-state`

## 1. Purpose of a Model in Spring Web Flow

**Spring Web Flow (SWF)** uses `view-state` to pause a multi-step web journey at a screen requiring user interaction. Users can enter information, send an `event` such as `next`, `back`, or `confirm`, and then Web Flow processes binding, validation, and selects the appropriate `transition`.

In an ordering journey, the form on the address step needs to keep its data when the user moves to the review step and returns to edit. Using parameters of a single HTTP request alone will not preserve data across multiple requests. Therefore, we use a **model object stored in a flow scope** and declare it on the view-state via the `model` attribute.

Short example:

```xml
<var name="checkoutForm"
     class="com.example.checkout.CheckoutForm" />

<view-state id="enterAddress"
            view="checkout/address"
            model="checkoutForm">
    <transition on="next" to="review" />
</view-state>
```

Here:

- `checkoutForm` is a **data object** created by Web Flow for a flow execution from the `<var>` declaration.
- `view="checkout/address"` selects the **view** to display. The view name is not the model name.
- `model="checkoutForm"` specifies the **object used as the form model** so fields in the request can be bound to it.
- The `next` event selects the transition from `enterAddress` to `review` if form processing conditions allow.

**Core takeaway:** `view` and `model` solve two different problems. `view` determines *which screen to display*; `model` determines *which object the screen's data is read from and updated on*.

## 2. Distinguishing `view-state`, Model Objects, and View Data

In traditional Spring MVC, developers usually prepare a `Model` in a controller and receive forms via `@ModelAttribute`. With Spring Web Flow, the state machine acts as the coordinator, while `view-state` integrates with views and binding. We need to distinguish:

| Component | Role | Example |
| --- | --- | --- |
| `<view-state>` | A state that pauses to render a screen and wait for an event | `enterAddress` |
| `view` | View name/path handled by the view resolver | `checkout/address` |
| `model` | Expression referencing the form model for binding | `checkoutForm` or `flowScope.checkoutForm` |
| Java form/DTO | Holds the properties the user enters | `CheckoutForm` |
| `flowScope` | Scope preserving data across states in the same flow | `flowScope.checkoutForm` |
| `viewScope` | Scope tied to the active view-state | `viewScope.shippingOptions` |
| `<binder>` | Restricts/customizes which properties are bound | `<binding property="email" />` |
| `<transition>` | Selects the next step based on an event | `on="next" to="review"` |

A view can require **multiple kinds of data**: a form object for input, a list of countries to select from, status messages, and read-only details. You do not need to cram everything into one DTO. Treat `model` as the **primary form model**, while display-only values can be placed into a view/flow scope according to your integration setup.

### 2.1. `model` Is Not the Name of an HTML Field

In flow XML:

```xml
<view-state id="enterContact" model="registrationForm">
    <transition on="next" to="review" />
</view-state>
```

The name `registrationForm` is used by Web Flow's expression resolver to find the **object**. In HTML, a field `name="email"` refers to a **property** of that object to bind. Do not write `model="email"` when your goal is to bind multiple fields of a `RegistrationForm`.

### 2.2. Why Not Bind Directly to a JPA Entity?

A `Customer` entity may contain `id`, `role`, `creditLimit`, or relationships that users should not be allowed to edit. Binding HTTP requests directly onto an entire entity risks **over-posting/mass assignment** and complicates transaction and lazy-loading boundaries.

A safer design is declaring a **form DTO** containing only the required input fields, restricting bindable properties, and passing the DTO into business logic through a service after validation and authorization checks.

## 3. Lifecycle of a Model in a `view-state`

Overview of one cycle in a `view-state`:

```mermaid
flowchart TD
    A["Flow enters view-state enterContact"] --> B["Resolve model in expression context"]
    B --> C["Prepare display data"]
    C --> D["Render view and issue continuation URL"]
    D --> E["Wait for request/event"]
    E --> F{"Which event?"}
    F -->|"next"| G["Binding + validation if enabled"]
    G -->|"Valid"| H["Transition to review"]
    G -->|"Invalid"| D
    F -->|"cancel"| I["Cancel transition, may skip binding/validation"]
    F -->|"other event"| J["Handle according to declared transition"]
```

This is the typical flow, not a guarantee of render counts or the exact order of every interceptor. Depending on transition configuration, binding can be disabled or extra validation can be handled by a validator/service.

When the flow pauses in a view-state, the model and necessary data must remain available so a later request can resume. With `<var>` at the root flow level, the object is normally retained with the **flow execution** and can be referenced across other states.

This differs from an object placed in `requestScope`: an object that lives for only one request is **not suitable** as a model across multiple states.

## 4. Two Common Ways to Initialize a Form Model

### 4.1. Declaring a Variable with `<var>`

When the form object has a suitable constructor and requires no complex business initialization:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <var name="registrationForm"
         class="com.example.registration.RegistrationForm" />

    <view-state id="enterDetails"
                view="registration/details"
                model="registrationForm">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review"
                view="registration/review"
                model="registrationForm">
        <transition on="back" to="enterDetails" />
    </view-state>
</flow>
```

`<var>` declares a **flow variable**; it is not a Spring singleton bean shared across all users. Two new root flow executions normally get **two independent form instances**. This is essential so multiple users or tabs do not overwrite each other's data.

The example above only illustrates declaring a model and transitioning between states; a real project needs end states and appropriate infrastructure wiring.

### 4.2. Initializing via a Spring Service in `<on-start>`

If a form needs default values, user profile data, or a draft loaded from a database, initialize it when the flow starts:

```xml
<on-start>
    <evaluate
        expression="registrationService.createForm()"
        result="flowScope.registrationForm" />
</on-start>

<view-state id="enterDetails"
            view="registration/details"
            model="flowScope.registrationForm">
    <transition on="next" to="review" />
</view-state>
```

With this approach, `createForm()` must return an object exposing the properties expected by the binder/view. If you use a variable created by `<var>`, avoid accidentally re-initializing **the same model** again in `<on-start>` without a reason: that increases the risk of overwriting data you want to keep.

**Do not create a new form on every render.** If you put `createForm()` inside `<on-render>` or `<on-entry>` logic without proper guards, returning to the state or re-rendering can wipe out already entered data. Initializing the model at the start of the journey or on an intentional transition is much easier to control.

### 4.3. Choosing the Right Model Expression

Two common reference styles:

```xml
<!-- Variable name resolved by the flow expression context. -->
<view-state id="enterName" model="registrationForm" />

<!-- Explicitly points to an attribute in flow scope. -->
<view-state id="enterEmail" model="flowScope.registrationForm" />
```

Not every name appears automatically in the expression context. If `registrationForm` is misspelled, the model is `null`, or the class lacks the matching property, the framework can throw errors during rendering, binding, or validation. Keep the declaration, resolved name, and view `modelAttribute` (if using Spring form tags) consistent.

## 5. Creating a Java Form Object

Suppose the business use case is delivery registration with four input values: name, email, address, and policy acceptance. You can use a simple JavaBean:

```java
package com.example.checkout;

public class CheckoutForm {
    private String fullName;
    private String email;
    private String deliveryAddress;
    private boolean acceptedPolicy;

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

    public String getDeliveryAddress() {
        return deliveryAddress;
    }
    public void setDeliveryAddress(String deliveryAddress) {
        this.deliveryAddress = deliveryAddress;
    }

    public boolean isAcceptedPolicy() {
        return acceptedPolicy;
    }
    public void setAcceptedPolicy(boolean acceptedPolicy) {
        this.acceptedPolicy = acceptedPolicy;
    }
}
```

Setters allow the binder to update properties when the user submits. If a project uses immutable types/records or constructor binding, verify support in your Web Flow version and conversion service; **do not assume** the JavaBean pattern above can be swapped for any immutable DTO without adjusting binding.

### 5.1. Constraint Validation Cannot Be Replaced by HTML `required`

The application should validate data on the server. With a compatible stack, you can attach Bean Validation constraints:

```java
// Illustrative constraints, placed on properties in an actual form class.
@NotBlank
private String fullName;

@NotBlank
@Email
private String email;

@NotBlank
private String deliveryAddress;

@AssertTrue
private boolean acceptedPolicy;
```

Bean Validation imports may come from `javax.validation.constraints` or `jakarta.validation.constraints` depending on the Spring/Java/Jakarta version your application uses. A validator must be integrated with Web Flow; adding annotations without configuring a matching validator does not guarantee constraints will run.

Note that `required="true"` on `<binding>` and `@AssertTrue` **are different**: the binder can require that a field is provided, while business rules still need to verify the checkbox is actually `true`.

## 6. Complete Flow Example: Enter Details → Review → Confirm

The following flow uses `CheckoutForm` as its model across multiple view-states. The events `next`, `back`, `confirm`, and `cancel` define the paths; entered data is preserved in the flow execution.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="checkoutForm"
         class="com.example.checkout.CheckoutForm" />

    <view-state id="enterDetails"
                view="checkout/details"
                model="checkoutForm">
        <binder>
            <binding property="fullName" required="true" />
            <binding property="email" required="true" />
            <binding property="deliveryAddress" required="true" />
            <binding property="acceptedPolicy" />
        </binder>

        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <view-state id="review"
                view="checkout/review"
                model="checkoutForm">
        <transition on="back" to="enterDetails"
                    bind="false" validate="false" />
        <transition on="confirm" to="completed">
            <evaluate
                expression="checkoutService.placeOrder(checkoutForm)"
                result="flowScope.orderId" />
        </transition>
    </view-state>

    <end-state id="completed"
               view="externalRedirect:contextRelative:/checkout/success" />
    <end-state id="cancelled"
               view="externalRedirect:contextRelative:/checkout/cancelled" />
</flow>
```

The example assumes you already have the Spring bean `checkoutService`, the `CheckoutForm` class, a flow registry/executor, Spring MVC integration, a view resolver, and the result routes. Beyond ensuring the form is valid, the service must **validate business rules, check authorization, and prevent duplicate order creation**.

### 6.1. Data Flow Across States

```mermaid
sequenceDiagram
    participant U as Browser
    participant F as Flow executor
    participant M as checkoutForm in flow
    participant S as checkoutService

    U->>F: GET /checkout (launch)
    F->>M: Initialize CheckoutForm
    F-->>U: enterDetails view + continuation URL
    U->>F: POST key + _eventId=next + form fields
    F->>M: Binding and validation
    F-->>U: review view (reads same model)
    U->>F: POST active key + _eventId=back
    F-->>U: enterDetails view, model retains data
    U->>F: POST active key + _eventId=next
    F-->>U: review view
    U->>F: POST active key + _eventId=confirm
    F->>S: placeOrder(checkoutForm)
    S-->>F: orderId
    F-->>U: End flow and redirect
```

Each continuation URL is issued by Web Flow according to its repository/configuration; do not guess or hardcode `execution` keys. When the user goes back via a **flow transition**, the model retains data for re-display. The browser Back button is not identical to a `back` event and may interact with older snapshots.

## 7. Rendering the Form with Spring MVC/JSP

If Web Flow integrates with Spring MVC and the views are JSP pages using Spring form tags, you can declare:

```jsp
<%@ taglib prefix="form" uri="http://www.springframework.org/tags/form" %>

<form:form method="post"
           modelAttribute="checkoutForm"
           action="${flowExecutionUrl}">
    <label for="fullName">Full Name</label>
    <form:input path="fullName" id="fullName" />
    <form:errors path="fullName" />

    <label for="email">Email</label>
    <form:input path="email" id="email" />
    <form:errors path="email" />

    <label for="deliveryAddress">Delivery Address</label>
    <form:textarea path="deliveryAddress" id="deliveryAddress" />
    <form:errors path="deliveryAddress" />

    <label for="acceptedPolicy">Accept Policy</label>
    <form:checkbox path="acceptedPolicy" id="acceptedPolicy" />
    <form:errors path="acceptedPolicy" />

    <button type="submit" name="_eventId_next" value="next">
        Next
    </button>
    <button type="submit" name="_eventId_cancel" value="cancel">
        Cancel
    </button>
</form:form>
```

Explanation:

1. `modelAttribute="checkoutForm"` selects the form backing object exposed in the view's model; it must match `model="checkoutForm"` in the view-state.
2. `path="email"` points to the `email` property of `CheckoutForm`; thus the class needs property accessors supported by the binder.
3. `form:errors` enables the view to display binding/validation errors when the adapter exposes those errors to the view context.
4. `action="${flowExecutionUrl}"` sends the POST back to the **active execution**, rather than posting to the start URL and launching a new flow.
5. `_eventId_next` and `_eventId_cancel` follow the button naming convention for emitting events matching `on="next"` and `on="cancel"`.

If Spring Security is enabled, POST forms require a CSRF token according to your security setup. Do not accidentally omit the token when writing forms manually. When displaying user input in read-only positions, HTML-escape appropriately; avoid interpolating unencoded strings directly into markup or scripts.

**UI stack note:** this pattern uses **JSP Spring form tags**. Thymeleaf has its own form binding syntax (such as `th:object`, `th:field`); JSF has its own components, EL, and lifecycle. Do not copy JSP syntax verbatim to other engines without checking their Web Flow integration mechanism.

### 7.1. Can the Review Page Read the Model?

In the `checkout/review` view, you can display values from the form model:

```jsp
<%@ taglib prefix="c" uri="http://java.sun.com/jsp/jstl/core" %>

<dl>
    <dt>Full Name</dt>
    <dd><c:out value="${checkoutForm.fullName}" /></dd>

    <dt>Email</dt>
    <dd><c:out value="${checkoutForm.email}" /></dd>
</dl>

<form method="post" action="${flowExecutionUrl}">
    <button type="submit" name="_eventId_back" value="back">
        Back to Edit
    </button>
    <button type="submit" name="_eventId_confirm" value="confirm">
        Confirm
    </button>
</form>
```

`c:out` escapes content when rendering HTML per JSTL convention. On the review page, if users do not need to modify form fields, render the data as text instead of adding inputs that could re-submit unchecked values. The service must still validate before saving the order.

## 8. Display Data Differs from Data Bound Into the Model

An address screen may need a list of provinces/cities and shipping options. These usually should not become arbitrarily mutable properties of `CheckoutForm`. You can load view-only data during rendering:

```xml
<view-state id="enterDetails"
            view="checkout/details"
            model="checkoutForm">
    <on-render>
        <evaluate expression="shippingService.availableMethods()"
                  result="viewScope.shippingMethods" />
    </on-render>

    <transition on="next" to="review" />
</view-state>
```

This example shows that the **form model** and **render-support data** can be separated. The view can read `shippingMethods` in the view context according to the integration setup; if you need to bind the selected shipping method, add an appropriate property such as `shippingMethodId` to the form and allow binding it.

### 8.1. Be Careful with `<on-render>`

Logic inside `<on-render>` can run every time the framework re-renders the view, including after validation errors or returning to the state. Therefore:

- Good fit: querying option lists, preparing **read-only** display data.
- Bad fit: creating orders, charging payments, sending emails, or resetting the whole form on every render.
- If a list is very large, consider pagination or service-level caching instead of holding large object graphs in `viewScope` or `flowScope`.
- When consistency matters, re-verify on submit that the client's chosen option is still valid at the time of the business operation.

When deriving auxiliary models from request data, explicitly define their scope and validation. Request parameters do not become trustworthy simply because they were used in `on-render`.

## 9. Choosing a Scope for the Model in a Multi-Step Journey

| Storage location | When to use | Notes |
| --- | --- | --- |
| `requestScope` | Needed only during the current request | Unsuitable for forms used across multiple steps |
| `viewScope` | Data tied to the active view-state | Lost when leaving the state; unsuitable for forms returned to from another state |
| `flowScope` | Form/variables serving multiple states in the same flow | Usually ideal for multi-step models |
| `conversationScope` | Shared context for a root flow and subflows in one journey | May outlive a child flow; avoid overusing |
| HTTP session | Data explicitly designed to be shared across independent flows | Risk of two tabs/flows overwriting each other if sharing one form |
| Database/draft storage | Data that must survive timeouts, logout, or deployments | Requires managing ownership, versioning, updates, and permissions |

### 9.1. Why Is `flowScope` Often a Good Choice?

If `checkoutForm` lives in `flowScope` or is declared via `<var>`, the `enterDetails` and `review` states in the same flow can reuse the object. Upon leaving a view-state, `viewScope` is discarded; putting a multi-step model in `viewScope` easily causes data loss when returning.

Conversely, if an entire form exists only in a single state, `viewScope` can fit if the flow logic and repository behavior allow it. **Choose a scope based on actual data lifetime**, not UI component names.

### 9.2. Transitioning Into a Subflow

A root flow and a subflow have separate `flowScope` instances. If a subflow needs part of the parent form's data, declare explicit inputs and outputs:

```xml
<subflow-state id="selectShipping" subflow="shippingOptions">
    <input name="currentAddress"
           value="flowScope.checkoutForm.deliveryAddress" />

    <transition on="done" to="review">
        <set name="flowScope.checkoutForm.shippingMethodId"
             value="currentEvent.attributes.shippingMethodId" />
    </transition>
</subflow-state>
```

The subflow must declare `<input name="currentAddress" />` and `<output name="shippingMethodId" ... />` on its matching end-state. This pattern avoids assuming a subflow automatically sees the parent's entire `flowScope`. Ensure `CheckoutForm` has a `shippingMethodId` property if implementing this example.

### 9.3. Where Does the Model Go When Execution Ends?

When a flow reaches an end-state, the execution can be cleaned up by the repository. Data in `flowScope` is not persistent storage. If you need to display an order the next day, use an `orderId` and a service/database instead of trying to resume an old `?execution=...` URL.

## 10. Binding: Restricting Updatable Fields

A form request can carry more HTTP parameters than the inputs shown in the UI. A user can craft a POST request containing:

```text
fullName=An Nguyen
email=an@example.test
deliveryAddress=...
role=ADMIN
price=0
```

If you bind freely onto an object with sensitive properties, the application can suffer from **mass assignment**. Therefore, `<binder>` on a view-state is useful for declaring the properties expected to accept input:

```xml
<view-state id="enterDetails"
            model="checkoutForm">
    <binder>
        <binding property="fullName" required="true" />
        <binding property="email" required="true" />
        <binding property="deliveryAddress" required="true" />
        <binding property="acceptedPolicy" />
    </binder>
    <transition on="next" to="review" />
</view-state>
```

Note that `required` on a binding checks presence/bindability under Web Flow's binding rules; it **does not replace** content validation such as valid email format, address length, policy acceptance, or service-layer security checks.

### 10.1. Nested Fields and Conversion

For nested properties like `address.cityId` or indexed lists like `items[0].quantity`, the binder must support the property path, valid intermediate objects, and appropriate converters.

If a form uses enums, `LocalDate`, `BigDecimal`, or numeric IDs, verify conversion from HTTP strings to Java types. A malformed value must produce a binding error clearly reported to the user, rather than silently passing through the `next` transition.

**Security rule:** IDs from a form are untrusted client-supplied input. When a service loads an address, order, or product by ID, it must verify ownership and business preconditions.

## 11. Validation and State Transitions

A flow typically needs validation at multiple layers:

1. **Binding/conversion:** can fields in the request map onto the model?
2. **Bean Validation or Web Flow validator:** are properties valid, present, and properly formatted?
3. **Service-layer business validation:** is the email already registered, is the order accessible, is the current price still valid?

Declaring `model` on a view enables binding/validation handling, but **a validator must be wired appropriately**. Depending on the version and configuration, Web Flow can integrate Bean Validation or state-specific validation methods on the model/validator. Do not assume annotations automatically execute in every project.

### 11.1. When Validation Fails

Suppose the user clicks `next` with an invalid email. With binding/validation enabled, the flow can:

- Record errors in the validation/message context.
- Stay in the current view-state.
- Re-render the form with the user's entered values and error messages.
- Skip executing business write actions or moving to `review`.

Tests should verify that **the state does not change**, errors are shown, and valid fields are preserved.

### 11.2. Back and Cancel Should Not Be Blocked by an Incomplete Form

If the user clicks Back or Cancel while the form is invalid, you can configure transitions to skip binding/validation:

```xml
<transition on="back" to="previous"
            bind="false" validate="false" />

<transition on="cancel" to="cancelled"
            bind="false" validate="false" />
```

However, if a `saveDraft` event needs to keep partially entered values, turning off binding completely prevents new inputs from updating the model. Designing `saveDraft` requires deciding **whether to bind** and **what level of validation** fits draft-saving requirements.

### 11.3. Do Not Use the Model as an Authentication/Authorization Mechanism

A model might hold `customerId` and `orderId`, yet those values can still originate from a request. Completing a state transition does not prove the user is authorized to place an order. The `confirm` step must call a service that enforces business validation, authorization, and consistent duplicate-request handling.

## 12. Common Mistakes When Declaring Models

| Symptom | Likely cause | How to fix |
| --- | --- | --- |
| Render/bind reports model not found | `model` points to wrong name, uninitialized variable, or unresolved expression | Check `<var>`, `<on-start>`, and target scope |
| Field does not update after POST | `name/path` mismatches property, missing setter, or binder blocks field | Check payload, JavaBean property, and `<binding>` |
| Clicking Next jumps back to step 1 | Form action points to start URL, missing continuation key | Use `flowExecutionUrl` or equivalent mechanism |
| Going to review then Back loses data | Model created in request/view scope or reset during render | Store DTO in `flowScope`, avoid resetting in `on-entry`/`on-render` |
| Invalid email still proceeds to review | Validator not wired or transition disables validation | Check validation setup and test negative cases |
| Cancel button requires filling out the form | Cancel transition still runs bind/validate | Consider `bind="false" validate="false"` |
| Wrong value type causes conversion error | Missing formatter/converter or invalid user input | Configure conversion service, display field errors |
| Two new tabs share the same data | Using singleton bean, static field, or shared session form | Use a per-flow-execution form and separate execution keys |
| Data needed in subflow is null | Confusing parent `flowScope` with child `flowScope` | Declare explicit `<input>` and `<output>` |
| Model grows too large, heap usage rises | Storing huge entity graphs, file bytes, or large lists across snapshots | Keep small IDs/DTOs, reload details via service |
| User modifies sensitive field via request | Unrestricted binder or binding directly to an entity | Allowlist fields, use a dedicated DTO, authorize in service |
| Order saved twice | Confirm submitted repeatedly, service lacks idempotency | Use proper transactions, unique constraints, or idempotency |

### 12.1. Step-by-Step Debugging Workflow for a Form Submit

Check in order:

1. **URL and session:** did the request hit the execution's continuation URL?
2. **Event:** does `_eventId` or `_eventId_next` match a declared transition?
3. **Model resolution:** does the `model` expression return the expected instance?
4. **Binding:** do HTTP field names map to JavaBean properties and the binder allowlist?
5. **Validation:** are there conversion errors or constraint violations?
6. **Transition/action:** if validation passes, does the service run and transition to the right state?

When logging errors, avoid logging sensitive personal data, session cookies, or entire form objects. Use a correlation ID and appropriate error codes.

## 13. Testing Models in a Multi-Step Journey

Combine **flow-level tests** with **HTTP integration tests**. The first group verifies states, binding, validation, and transitions when firing events; the second checks rendered form views, session cookies, execution keys, and actual redirects.

### 13.1. Test Case Matrix

| Test case | Input / event | Expectation |
| --- | --- | --- |
| Launch | Request start URL `/checkout` | New model created, initial state `enterDetails` |
| Valid Next | Submit all fields, `_eventId=next` | Model bound and transitions to `review` |
| Next missing email | Submit `next` with empty `email` | Stays on input screen and displays error |
| Invalid email format | Submit non-email string | Validator reports error when configured |
| Back from review | `_eventId=back` | Returns to `enterDetails`, form retains entered values |
| Cancel with empty form | `_eventId=cancel` | Ends via transition, not blocked by required fields |
| Successful Confirm | `_eventId=confirm` from `review` | Service receives validated data; flow ends |
| Confirm from input state | Send `confirm` at `enterDetails` | Must not skip states to place an order |
| Non-allowlisted field | Extra `role=ADMIN` or `price=0` | Sensitive properties remain unchanged |
| Two start requests | Launch two checkouts in one HTTP session | Each execution has its own model when repository supports it |
| Expired session | Send event with key after session expires | Old model cannot be resumed; recovery path provided |
| Retry confirm | Send two confirm events | Does not create two orders due to missing guard |

### 13.2. Flow-Level Pseudo-Test Pattern

```text
launchFlow("checkout")
assertCurrentState("enterDetails")

setCurrentRequestParameters(
    fullName="An Nguyen",
    email="an@example.test",
    deliveryAddress="Hanoi",
    acceptedPolicy="true"
)
signalEvent("next")
assertCurrentState("review")
assertFlowModel("checkoutForm").email == "an@example.test"

signalEvent("back")
assertCurrentState("enterDetails")
assertFlowModel("checkoutForm").fullName == "An Nguyen"
```

This is **pseudocode illustrating the assertions you want**, not a directly runnable API. Spring Web Flow's test classes and how `MockExternalContext` is built depend on library/version; use the matching test support classes to implement the scenario. When testing HTTP with MockMvc, preserve `MockHttpSession` across requests and extract the active continuation URL from the response/view instead of hardcoding `execution=e1s1`.

### 13.3. Regression Testing After Configuration Changes

After changing the SpEL/Unified EL parser, form binding, conversion service, validator, or view engine, re-test:

- Does the model expression still resolve the right object in flow scope?
- Do form tags/Thymeleaf/JSF read data and validation errors properly?
- Do `next`, `back`, and `cancel` buttons emit the right events?
- On validation error, do users still see the values they entered?
- Do subflows receive and return data per contract?
- On session expiration, is there an appropriate recovery path?

## 14. Practice Exercises

### Exercise 1 — Choosing Where to Initialize the Model

A booking flow has three states: `enterCustomer` → `selectTime` → `review`. Customer data must stay intact when going back from `review`. Where should `BookingForm` be stored?

**Suggested answer:** use a model belonging to the flow execution, such as `<var name="bookingForm" class="...BookingForm" />` or create it in `<on-start>` and store it in `flowScope.bookingForm`. Do not recreate the form inside each view-state's `<on-render>`.

### Exercise 2 — Finding Bugs in a JSP Form

The flow defines:

```xml
<view-state id="enterEmail" model="registrationForm">
    <transition on="next" to="review" />
</view-state>
```

But the JSP uses:

```jsp
<form:form modelAttribute="user" action="/registration">
    <form:input path="email" />
    <button type="submit" name="_eventId_next">Next</button>
</form:form>
```

**Question:** what are at least two issues to check?

**Suggested answer:** `modelAttribute="user"` does not match the `registrationForm` model, and `action="/registration"` looks like a start URL without an execution key. Align the model attribute with what the view actually receives and use Web Flow's continuation URL; also add `method="post"` and CSRF protection as needed.

### Exercise 3 — Validation When Going Back

The user is at `review` and wants to click `back` while a field is invalid. How do you avoid blocking the back action?

**Suggested answer:** on the back transition, use `bind="false"` and `validate="false"` if you do not need to capture new data from the review view. If you want to preserve fields being edited in the same request, design selective binding intentionally instead of disabling everything.

### Exercise 4 — Passing a Model to a Subflow

The root flow holds `flowScope.checkoutForm.deliveryAddress`, and a shipping-options subflow needs the address and returns `shippingMethodId`.

**Hint:** pass the address via `<input>`; the subflow declares the input and returns the value via `<output>`. The parent reads the output on the `done` transition and updates the appropriate form property. Do not assume the subflow automatically has the root flow's `flowScope.checkoutForm`.

### Exercise 5 — Binding Security

A form lets users edit name and email, but someone adds `role=ADMIN` to the request. Why is declaring the right `model` alone not enough protection?

**Answer:** declaring `model` only identifies the target object for binding; it does not replace property allowlisting or authorization. Use a form DTO containing only needed fields, configure the binder to allow only desired properties, and enforce authorization in the service before mutating data.

## 15. Key Takeaways

- In Spring Web Flow, `view-state` selects the screen; the **`model` attribute specifies the form object** used for rendering and binding.
- You can initialize the model via **`<var>` or `<on-start>`** and store it in the right scope. For multi-step forms, **`flowScope`** is usually better than `requestScope` or `viewScope`.
- `view`, `model`, JavaBean properties, and the view engine's `modelAttribute` are distinct layers that must stay consistent.
- `<binder>`, the conversion service, and validators control how the model is updated; **business validation and authorization** still belong in the service layer.
- `next`, `back`, `cancel`, and `confirm` may require different binding/validation settings; forms must post events to the **continuation URL**, not the start URL.
- Render-support data such as option lists should stay separate from the form model, and write operations should be avoided in `<on-render>`.
- With subflows, pass data explicitly through inputs and outputs. When a flow ends or a session expires, rely on persistent storage rather than a form model remaining in the execution.
