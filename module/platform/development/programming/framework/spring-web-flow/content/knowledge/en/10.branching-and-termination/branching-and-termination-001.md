# Decision-state and Conditional Checks with `if` in Spring Web Flow

In a multi-step web journey, not every navigation decision comes from a button click. After a user enters shipping information, the application may need to automatically check the service area; after receiving an application, the system may need to automatically choose between a review step and a screen requesting additional documents. **Spring Web Flow (SWF)** models this kind of branching using `decision-state`: a control state that reads a condition and automatically transitions to the next state.

This topic belongs to the **Branching and Termination** chapter. This lesson explains how to write `<decision-state>` with `<if>`, when the condition is evaluated, how to combine it with form binding, validation, `action-state`, and `end-state`, as well as how to test true, false, and error branches. The goal is to express navigation logic clearly right inside the flow definition when integrating Spring Web Flow with Spring MVC.

## 1. What Problem Does `decision-state` Solve?

Consider an order placement flow:

1. The buyer enters an address and selects a shipping method.
2. The system checks whether the address is within the service area.
3. If valid, the system checks the minimum total amount; if not, it displays instructions to fix the address.
4. If both conditions pass, the buyer reviews and confirms the order.

In a traditional controller, these rules easily get scattered across multiple `if/else` branches and multiple URLs. With Spring Web Flow, **navigation** is represented by states and transitions, while **business rules** can be placed in a separate service or model.

| Concept | Responsibility | Waits for user interaction? |
|---|---|---|
| `view-state` | Renders the UI, receives events from forms/buttons, handles binding and validation | Yes |
| `action-state` | Executes an action/service and transitions based on the action result | No |
| `decision-state` | Evaluates a Boolean condition to select the target state | No |
| `subflow-state` | Calls a subflow, waits for the subflow to finish, and returns an outcome | Possibly, via the subflow |
| `end-state` | Terminates the flow and can return an outcome to the parent flow | No |

**Core characteristic:** `decision-state` does not render an input page. When the flow enters this state, SWF evaluates the conditional expression and **transitions immediately** along the corresponding branch.

## 2. Syntax of `<decision-state>` and `<if>`

Minimal example:

```xml
<decision-state id="checkEligibility">
    <if test="eligibilityService.isEligible(flowScope.application)"
        then="reviewApplication"
        else="notEligible" />
</decision-state>
```

In this example, `eligibilityService` is a Spring bean provided by the application, `application` is an object already stored in `flowScope`, and `reviewApplication` and `notEligible` are IDs of other states in the same flow.

| Element | Meaning |
|---|---|
| `<decision-state id="checkEligibility">` | Declares a decision state with ID `checkEligibility` |
| `<if .../>` | Declares a conditional check for navigation |
| `test="..."` | An expression that returns a Boolean value |
| `then="reviewApplication"` | Target state when the condition is true |
| `else="notEligible"` | Target state when the condition is false |

Read as a sentence: *Upon reaching `checkEligibility`, if `eligibilityService.isEligible(...)` is true, transition to `reviewApplication`; otherwise, go to `notEligible`.*

### 2.1. When Is the Condition Evaluated?

The condition in `test` is evaluated **when the flow enters `decision-state`**. It is not continuously re-evaluated automatically while the user is viewing a preceding `view-state`.

A typical processing sequence:

```mermaid
flowchart LR
    A["view-state: editApplication"] -->|"event next"| B{"decision-state: checkEligibility"}
    B -->|"test = true"| C["view-state: reviewApplication"]
    B -->|"test = false"| D["view-state: notEligible"]
```

The `next` button triggers an **event ID** to leave `editApplication`; `checkEligibility` then relies on a **Boolean** to choose the branch. These two mechanisms can follow one another, but they are not the same thing.

### 2.2. Writing `test` Expressions

In an SWF configuration using SpEL, a condition can compare model properties or invoke a read-only method on a Spring bean:

```xml
<!-- Compare a string value -->
<if test="flowScope.application.type == 'BUSINESS'"
    then="companyDetails" else="personalDetails" />

<!-- Compare numbers, using word operators for readability in XML -->
<if test="flowScope.cart.totalAmount ge 100000"
    then="reviewOrder" else="belowMinimum" />

<!-- Call a service business rule -->
<if test="permissionService.canProceed(flowScope.application)"
    then="reviewApplication" else="accessDenied" />
```

The three snippets above are **independent examples**, not three `<if>` tags to paste into the same decision-state. Names like `application`, `cart`, `permissionService`, and the target states are sample components defined by the application.

Common operators in SpEL expressions:

| Need | Example |
|---|---|
| Equal / not equal | `flowScope.user.role == 'ADMIN'`, `flowScope.user.status != 'LOCKED'` |
| Greater than, less than | `flowScope.cart.itemCount gt 0`, `flowScope.cart.itemCount le 10` |
| Combining conditions | `flowScope.person.age ge 18 and flowScope.person.verified == true` |
| One of several conditions | `flowScope.order.channel == 'WEB' or flowScope.order.channel == 'MOBILE'` |
| Checking for `null` | `flowScope.application != null` |
| Calling a method returning Boolean | `approvalService.isAllowed(flowScope.application)` |

In XML attributes, the `<` character must be escaped as `&lt;`; the `&` in `&&` must also be escaped. To reduce syntax errors, you can use `lt`, `le`, `gt`, `ge`, `and`, and `or`.

```xml
<!-- Valid XML syntax when a less-than sign is needed -->
<if test="flowScope.customer.age &lt; 18"
    then="underAge" else="adult" />
```

The value of `test` must be a Boolean or an expression that the expression evaluator can validly convert to a Boolean. An expression with a wrong variable name, an unhandled null, or an error when calling a service can cause the flow to throw an exception. **The `else` branch is not a place that automatically catches exceptions**.

### 2.3. Guarding Against `null` Data

An example like `flowScope.application.customer.age ge 18` assumes `application` and `customer` always exist. If an intermediate value is `null`, accessing the next property can fail.

You can check conditions in order:

```xml
<decision-state id="checkAdult">
    <if test="flowScope.application != null and
              flowScope.application.customer != null and
              flowScope.application.customer.age ge 18"
        then="adultReview"
        else="completeInformation" />
</decision-state>
```

In addition to checking inside `test`, ensure the model has been initialized and the form has been validated in the previous step. A guard like the one above helps route missing data along an expected branch; it does not replace form validation.

## 3. Complete Example: Branching in Checkout

Suppose the application has a class `com.example.checkout.CheckoutDraft` with two properties: `shippingCountry` (a country code string) and `totalAmount` (`BigDecimal`). Demo rules:

- Only supports shipping within Vietnam: `shippingCountry == 'VN'`.
- The order must have a total amount of at least 100,000 VND.
- The buyer reviews the information before confirming.
- When the order placement service reports success, the flow ends; when it fails, allow viewing the error and going back.

Diagram of all branches:

```mermaid
flowchart TD
    A["editCheckout (view)"] -->|"next: binding + validation"| B{"checkCountry"}
    A -->|"cancel"| X(["cancelled (end)"])
    B -->|"VN"| C{"checkMinimum"}
    B -->|"other than VN"| D["unsupportedCountry (view)"]
    C -->|"at least 100,000 VND"| E["reviewCheckout (view)"]
    C -->|"below minimum"| F["belowMinimum (view)"]
    D -->|"edit"| A
    F -->|"edit"| A
    E -->|"back"| A
    E -->|"confirm"| G["placeOrder (action)"]
    G -->|"success"| H(["completed (end)"])
    G -->|"failure"| I["submitError (view)"]
    I -->|"back"| E
```

Illustrative XML flow definition:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <!-- Initialize a model for the flow, reused across multiple screens. -->
    <var name="checkout" class="com.example.checkout.CheckoutDraft" />

    <view-state id="editCheckout"
                view="checkout/edit"
                model="checkout">
        <transition on="next" to="checkCountry"
                    bind="true" validate="true" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <!-- First decision: is the shipping country supported? -->
    <decision-state id="checkCountry">
        <if test="flowScope.checkout.shippingCountry == 'VN'"
            then="checkMinimum"
            else="unsupportedCountry" />
    </decision-state>

    <!-- Second decision: has the total amount reached the minimum? -->
    <decision-state id="checkMinimum">
        <if test="flowScope.checkout.totalAmount ge 100000"
            then="reviewCheckout"
            else="belowMinimum" />
    </decision-state>

    <view-state id="unsupportedCountry"
                view="checkout/unsupported-country">
        <transition on="edit" to="editCheckout" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="belowMinimum"
                view="checkout/below-minimum">
        <transition on="edit" to="editCheckout" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="reviewCheckout" view="checkout/review">
        <transition on="back" to="editCheckout" />
        <transition on="confirm" to="placeOrder" />
    </view-state>

    <!-- Action returns outcome success or failure. -->
    <action-state id="placeOrder">
        <evaluate expression="checkoutService.placeOrder(flowScope.checkout)" />
        <transition on="success" to="completed" />
        <transition on="failure" to="submitError" />
    </action-state>

    <view-state id="submitError" view="checkout/error">
        <transition on="back" to="reviewCheckout" />
    </view-state>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" />
</flow>
```

This is an illustrative flow for practice; it requires the corresponding view templates, model, validator, Spring beans, and MVC/Web Flow integration configuration to run in a real application. `checkoutService.placeOrder(...)` must return an outcome compatible with the transitions (such as the string `success` or `failure`). Exceptions thrown by the service must be handled separately and do not automatically turn into `failure`.

### 3.1. Connection Point Between Form and decision-state

The `checkout/edit` view can send an event via a submit button:

```jsp
<form:form method="post"
           action="${flowExecutionUrl}"
           modelAttribute="checkout">
    <label for="shippingCountry">Shipping country</label>
    <form:input path="shippingCountry" id="shippingCountry" />
    <form:errors path="shippingCountry" />

    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form:form>
```

A request sending `_eventId_next` is the signal that triggers the `on="next"` transition. If binding/validation succeeds, SWF transitions into `checkCountry` and evaluates the condition. If the form data is invalid, the transition can be blocked to re-render the view with validation errors before reaching the decision-state.

Note that `totalAmount` should not be accepted directly from an arbitrary price input field submitted by the user and immediately used to confirm an order. In a real application, calculate or verify the total amount on the server side; this illustration assumes the model already holds a valid amount.

### 3.2. Why Use Two decision-states?

The two rules have a clear priority: **check the country first, then check the total amount**. Using `checkCountry` and `checkMinimum` lets you:

1. See the processing order just by reading the flow diagram.
2. Have stable state IDs for logging, testing, and diagnosing why a wrong branch was taken.
3. Refactor or replace each rule without modifying the input screen.
4. Avoid a very long Boolean expression that is hard to read and makes it difficult to identify which condition failed.

For a simple rule, a single `decision-state` and a single `<if>` are usually enough. For multiple independent branches, you can chain multiple decision-states sequentially or move the calculation of a **multi-state business outcome** into an `action-state`.

## 4. What Data Is Used for Branching?

The `test` expression is evaluated in the context of the flow. Some common data sources:

| Source | Typical Usage | Notes |
|---|---|---|
| `flowScope` | Reads the model accumulated across multiple steps | Suitable for wizard state; data must be initialized |
| `viewScope` | Reads data belonging only to a single view-state | Do not rely on old `viewScope` data after leaving the view |
| `requestParameters` | Reads current request parameters | Client-controlled; must be validated first |
| Spring bean/service | `eligibilityService.isEligible(...)` | Should be a clear check with minimal side effects |
| Action result stored in scope | Reads a flag/result precomputed by an action | Useful for complex checks or external system calls |

A good design is **input form → binding/validation → check via decision-state → transition to the appropriate view/action/end-state**. Sensitive information and decisions such as granting permissions or approving transactions must still be verified at the business layer before performing actual side effects.

### 4.1. Using Precomputed Results Instead of Calling Services Repeatedly

Not every condition should be executed directly inside `test`. For example, a review process that depends on multiple external services or needs to record a rejection reason can be separated out:

```xml
<action-state id="evaluateApplication">
    <evaluate expression="approvalEvaluationAction.execute(flowRequestContext)" />
    <transition on="success" to="routeApproval" />
    <transition on="error" to="evaluationFailed" />
</action-state>

<decision-state id="routeApproval">
    <if test="flowScope.approvalResult.approved"
        then="approvalReview"
        else="rejectionReview" />
</decision-state>
```

In this XML snippet, `approvalEvaluationAction` is an action bean registered with Spring that has an `execute(RequestContext)` method returning an `Event`. The core of the method can be implemented as follows:

```java
@Override
public Event execute(RequestContext context) {
    Application application =
            (Application) context.getFlowScope().get("application");
    try {
        ApprovalResult result = approvalService.evaluate(application);
        context.getFlowScope().put("approvalResult", result);
        return new Event(this, "success");
    } catch (ApprovalServiceUnavailableException ex) {
        return new Event(this, "error");
    }
}
```

When the action returns `success`, the transition proceeds to `routeApproval`. The then/else rule continues based on the computed Boolean `approvalResult.approved`. If the service is unavailable, the action transitions to `evaluationFailed` via the `error` outcome. The types `Application`, `ApprovalResult`, `ApprovalServiceUnavailableException`, and the bean `approvalEvaluationAction` are illustrative business components that must be defined and configured by the application; uncaught exceptions continue through SWF's error-handling mechanism.

### 4.2. Checking Access Permissions and Trusted Data

A URL or `_eventId` parameter can be forged by the client. Critical checks must reside on the server and be performed at the time of the business action. For example, using `permissionService.canProceed(...)` to choose a view can make the UI clearer, but `placeOrder` or `approveApplication` still needs to verify the user, target object, and permissions before writing data.

In particular, never use a client-submitted field like `isAdmin=true` as an authorization condition. Retrieve roles, permissions, and record status from a trusted server-side source.

## 5. How Do `decision-state`, `action-state`, and Events Differ?

On the surface, all three can advance the flow to the next state. However, the navigation signals are not the same:

| Situation | Branch Selection Mechanism | Example |
|---|---|---|
| User clicks a button in a `view-state` | Transition matches **event ID** | `on="next"`, `on="cancel"` |
| Flow enters a `decision-state` | Evaluates a **Boolean** in `<if test="...">` | `then="approved"`, `else="rejected"` |
| `action-state` invokes a Java action | Action result is mapped to an **outcome event** | `on="success"`, `on="failure"` |
| Subflow finishes | The `end-state` ID in the subflow becomes the outcome for the parent flow | `on="verified"`, `on="cancelled"` |

**When choosing a state:** use `decision-state` for a true/false check that does not require displaying a screen; use `action-state` when business logic must execute and branch on the result; use `view-state` when the user needs to enter or confirm information.

Do not try to invent `true`/`false` event IDs just to replace a `decision-state`. Conversely, do not stuff database update statements into a `test` expression: when the flow is re-executed or receives duplicate requests, a check with side effects becomes hard to control.

## 6. Branching and Ending a Flow

A decision-state by itself **does not end a flow**. It only passes control to the target state. If a branch must stop the workflow, point it to an `end-state`:

```xml
<decision-state id="checkApplicationState">
    <if test="flowScope.application.cancelled"
        then="cancelled"
        else="reviewApplication" />
</decision-state>

<end-state id="cancelled" />
```

Upon entering `end-state`, the flow execution ends, and data in scopes tied to the flow is no longer used as the state of a running flow. If the flow is a **subflow**, the `end-state` ID also serves as the outcome for the parent flow to select a transition:

```xml
<!-- Defined in the parent flow -->
<subflow-state id="verifyAddress" subflow="addressVerification">
    <transition on="verified" to="reviewOrder" />
    <transition on="rejected" to="editAddress" />
</subflow-state>
```

```xml
<!-- End states in the subflow -->
<end-state id="verified" />
<end-state id="rejected" />
```

Placing `end-state` appropriately helps prevent dangling flows. However, **you should not end immediately on every rejection branch**. If the user can edit the application, route them to a `view-state` that displays the reason and has a transition to go back; reserve `end-state` for cases that genuinely terminate.

## 7. Error Handling, Loops, and Consistency

### 7.1. A Condition Returning `false` vs. an Execution Error

`false` is a valid check result: `then` is not selected, and the system follows `else`. However, if the `test` expression fails due to a wrong property name, a `null` model, or an exception thrown by a service, that is a **processing error**. You should not treat that error as a business rejection result.

A safe implementation validates input data, extracts complex calls into an action/service, and configures exception handling appropriate for the application. If the flow needs to display a message, standardize the business error code in a scope and navigate to a recoverable view.

### 7.2. Avoiding Automatic Loops

Example of a design flaw:

```xml
<decision-state id="checkStock">
    <if test="flowScope.item.inStock"
        then="reviewItem"
        else="checkStock" />
</decision-state>
```

If `inStock` is always `false`, this state transitions back to itself continuously without waiting for the user to change the data. Fix this by routing the failure branch to a `view-state` that allows choosing another product, or to an `end-state` if the journey must stop.

### 7.3. Data Changing Between Check and Confirmation

A decision such as `stockService.isAvailable(...)` is only accurate at the time of evaluation. Inventory, user permissions, and account balances can change before the user clicks confirm.

Therefore:

- `decision-state` helps navigate based on the current state.
- The service layer must **re-verify critical conditions** when placing an order, processing a payment, or approving.
- Write operations should have duplicate-submission protection or safe repeatability (idempotency) where appropriate.
- Do not store connection objects, open transactions, or unnecessary session data in `flowScope`.

### 7.4. Back, Refresh, and Multiple Tabs

A flow typically keeps wizard data in execution/session storage according to SWF's repository configuration. When the user goes back and then continues, the decision expression is evaluated using the data present at the moment that state is entered. Test cases such as form resubmission, page refresh, opening the same journey in multiple tabs, and using a stale flow execution URL; some cases may require a recovery notice or restarting the flow instead of normal navigation.

## 8. Testing Branches with a Decision Table

A small test-case table helps avoid missed branches and helps verify both binding/validation before entering the decision-state:

| Scenario | Input Data | Expected State | What to Verify |
|---|---|---|---|
| Supported country, sufficient amount | `VN`, `150000` | `reviewCheckout` | Passes through both `checkCountry` and `checkMinimum` |
| Unsupported country | `US`, `150000` | `unsupportedCountry` | Does not reach `checkMinimum` |
| Valid country, low amount | `VN`, `50000` | `belowMinimum` | False branch of `checkMinimum` |
| Missing country | Empty string | `editCheckout` if blocked by form validator | Validation error present, has not entered decision-state |
| Missing amount | `VN`, `totalAmount=null` | Validation error screen or designed handling branch | No unexpected null error occurs |
| User clicks cancel | Event `cancel` | `cancelled` | Does not enforce binding on an incomplete form |
| Order placed successfully | Action outcome `success` | `completed` | Flow ends |
| Service reports business failure | Action outcome `failure` | `submitError` | Displays appropriate recovery information |
| Condition calling service throws exception | E.g., external system timeout | Configured error handling | Not confused with the `else` branch |

When using Spring Web Flow's flow testing support (such as the XML flow test class appropriate for your version), start the flow with a test model, send the `next` event from `editCheckout`, and assert the resulting state after the decision-states. Beyond the happy path, write separate tests for every `else` branch, `null` inputs, and service errors. For Spring MVC integration tests, also verify requests with an execution key, binding/validation errors, and navigation on refresh/back.

A short checklist when you see a flow taking the wrong branch:

1. Confirm whether the current state and the event ID from the form match the declared transitions.
2. Check whether form binding and validation succeeded before entering `decision-state`.
3. Inspect the actual values of the properties in `flowScope` read by `test`.
4. Determine whether the expression returns `true`, `false`, or throws an exception.
5. Cross-check the IDs in `then`/`else` with the target states and verify there is no unintended loop.
6. Retest cases where data changes between the check and the final action execution.

## 9. Hands-on Exercise

Build a business account registration flow with the following steps:

1. A `view-state` `enterProfile` that allows entering the business name, country, and employee count; bind the data to a model kept in `flowScope`.
2. A `decision-state` `checkCountry` using `<if>` to branch between supported and unsupported countries.
3. Next, a `decision-state` `checkTeamSize` checking the employee count threshold; users meeting the condition proceed to `reviewProfile`, while those falling short are asked to adjust their subscription plan.
4. An `action-state` `createAccount` calling a service to execute and emitting outcomes `success`/`failure`. The success branch leads to `end-state` `completed`; the failure branch leads to a view explaining the issue and how to recover.
5. Write tests for four paths: both conditions true; invalid country; employee count out of range; binding/validation error. Add tests for a service exception and for ensuring the flow does not loop on itself.

**Completion criteria:** reading the flow definition alone makes it clear *what condition is checked, when it is checked, where the data comes from, what the target state is, and which cases actually end the flow*. When business rules change, the navigation structure remains clear and provides solid anchor points for adding tests or recovery handling.
