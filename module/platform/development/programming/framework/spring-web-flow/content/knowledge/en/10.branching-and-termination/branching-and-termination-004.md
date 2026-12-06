# Choosing `decision-state` vs. `action-state` by Responsibility

## 1. The Problem: Both Branch, Yet Different Responsibilities

In **Spring Web Flow** (`SPRING_WEB_FLOW`), a multi-step web journey is modeled using **states**, **events**, **transitions**, and **subflows** rather than scattering navigation logic across controllers. In the **Branching and Termination** chapter, the two state types most easily confused are `decision-state` and `action-state`.

Suppose a user submits a service registration form. The application must decide:

- If valid identity information is already present, go to the review step.
- If additional documents are needed, open the document supplement step.
- When clicking **Confirm**, call a service to record the registration and transition to the completion screen.
- If the service does not succeed, display an appropriate error without creating a duplicate record.

Both state types can lead to a next state, but their design purposes differ:

- **`decision-state`:** expresses **a rule for picking a path**, typically a simple conditional check that only reads existing data.
- **`action-state`:** **executes one or more actions** and then reacts to the **outcome event** of those actions, such as calling a service, preparing data, executing a command, or receiving a business status.

> **Practical rule:** If the primary question is "**which branch should be taken based on existing data?**", consider `decision-state`. If the primary question is "**what work needs to be performed before knowing the outcome to proceed?**", consider `action-state`.

This is a **design convention**, not an absolute technical limitation: an `action-state` can still call a pure Boolean method to pick `yes/no`. Nevertheless, using the right state for its responsibility makes flows easier to read, easier to test, less prone to unintended side effects, and easier to recover on failure.

### Learning Objectives

After this lesson, you will be able to:

1. Explain the mechanism of `<decision-state>` with `<if test="..." then="..." else="..."/>`.
2. Explain `<action-state>`, `<evaluate>`, and transitions based on outcome events.
3. Read the mapping from `Boolean`, `String`, `Enum`, and other return types accurately.
4. Separate the **execution** step from the **decision** step within the same flow.
5. Apply form binding, validation, flow scope, exception handling, and `end-state` in the right places.
6. Choose testing strategies to avoid wrong-branch errors and repeated business execution.

## 2. Navigation Map of a Flow

```mermaid
flowchart TD
    V["view-state: enter info"] -->|"event continue, valid form"| D{"decision-state: delivery needed?"}
    D -->|"true"| A["action-state: calculate shipping fee"]
    D -->|"false"| R["view-state: review"]
    A -->|"success"| R
    R -->|"event confirm"| S["action-state: save order"]
    S -->|"success"| E["end-state: completed"]
    R -->|"event back"| V
    V -->|"event cancel"| C["end-state: cancelled"]
```

In the diagram:

- `view-state` **renders the UI and pauses** the flow to wait for a user event.
- `decision-state` reads a condition and transitions to another state **without rendering a form itself**.
- `action-state` executes an action and transitions by outcome **without rendering a form itself**.
- `end-state` terminates the flow and returns an outcome to the handler or to a parent flow calling it as a subflow.

A single HTTP request can pass through **multiple** decision/action states before pausing at a `view-state` or terminating. Do not assume "one state equals one page" or "one state equals one request."

## 3. `decision-state`: Only Deciding Which Branch to Take

Basic syntax:

```xml
<decision-state id="routeDelivery">
    <if test="checkoutDraft.requiresDelivery()"
        then="prepareDelivery"
        else="reviewOrder" />
</decision-state>
```

Meaning:

| Attribute | Function |
| --- | --- |
| `id` of `decision-state` | State name for other transitions to point to |
| `test` | Expression returning a Boolean value to evaluate branches |
| `then` | Target state when the condition is true |
| `else` | Target state when the condition is false |

In the example, `checkoutDraft` is the flow model, and `requiresDelivery()` is a method on the model. If it returns `true`, Web Flow enters `prepareDelivery`; if `false`, it goes straight to `reviewOrder`.

This mechanism fits when the data needed for the decision **is already available** and the check can be performed instantaneously.

### 3.1. Advantages of `decision-state`

- The conditional expression is shown **directly** in XML: readers immediately see the `then` and `else` branches.
- No need to mentally translate `true` into a `yes` event name and write two `<transition>` elements.
- Separates path selection from form/view, business actions, and request data.
- A single state can serve as a shared routing point after multiple entry paths.

### 3.2. Conditions Should Be Pure and Inexpensive

A method called in `test` can technically perform I/O, send emails, or write to a database, but that is a **bad design smell**:

```xml
<!-- Avoid: predicate with side effects and a misleading method name. -->
<decision-state id="routePayment">
    <if test="paymentService.chargeCardAndReturnSuccess(draft)"
        then="finished"
        else="paymentFailed" />
</decision-state>
```

The issue is not that Web Flow forbids expressions from calling services; the issue is that a "condition check" has **side effects**. If the flow is retried or an old snapshot is restored, the operation can run again without maintainers noticing.

Prefer:

```xml
<action-state id="chargePayment">
    <evaluate expression="paymentService.charge(draft, operationKey)" />
    <transition on="APPROVED" to="finished" />
    <transition on="DECLINED" to="paymentFailed" />
</action-state>
```

This example assumes `charge` returns an enum with constants `APPROVED` and `DECLINED`. In a real project, you must still handle timeouts, exceptions, undetermined statuses, and idempotency.

### 3.3. When There Are More Than Two Branches

A testable approach is splitting into small decision states, each representing one question:

```xml
<decision-state id="checkAccount">
    <if test="registration.existingCustomer"
        then="checkVerification"
        else="createAccount" />
</decision-state>

<decision-state id="checkVerification">
    <if test="registration.verified"
        then="review"
        else="verifyIdentity" />
</decision-state>
```

The benefit is that each condition has a clear name, question, and target. When there are many branches or complex logic, you can move the rules into a **domain service** returning an enum result, and then use `action-state` to dispatch by outcome, or compute the result and use separate decision-states.

## 4. `action-state`: Execute an Action, Then Select a Transition

Common syntax:

```xml
<action-state id="calculateDeliveryFee">
    <evaluate expression="deliveryService.quote(checkoutDraft)"
              result="flowScope.deliveryQuote" />
    <transition on="success" to="reviewOrder" />
</action-state>
```

Here there are **two distinct results**:

1. **Result data:** `deliveryService.quote(...)` returns a DTO, stored in `flowScope.deliveryQuote` via `result`.
2. **Navigation event:** the action's outcome is converted by Web Flow into an event and matched against `<transition on="...">`. For a regular DTO return value, the event is `success`.

An `action-state` is not a UI page; it runs actions when entered and looks for a matching transition. The operation may be a pure calculation, a data query, a business command, or an integration service call.

### 4.1. Cases Well Suited for `action-state`

- Calling `orderService.submit(...)` to save an order and proceeding based on the result.
- Reading data from an API or database and storing the result in `flowScope`.
- Calculating prices or checking limits via a service and using the resulting DTO in the next view.
- Executing an action and branching on the returned `Enum`/`String`/`Boolean` status.
- Isolating a clear business operation for logging, timing, and independent testing.

### 4.2. `action-state` Can Handle Boolean Conditions

Example from the Spring Web Flow documentation:

```xml
<action-state id="moreAnswersNeeded">
    <evaluate expression="interview.moreAnswersNeeded()" />
    <transition on="yes" to="answerQuestions" />
    <transition on="no" to="finish" />
</action-state>
```

If `moreAnswersNeeded()` returns `true`, the event is `yes`; if `false`, the event is `no`.

The same idea can be expressed more concisely with `decision-state`:

```xml
<decision-state id="moreAnswersNeeded">
    <if test="interview.moreAnswersNeeded()"
        then="answerQuestions"
        else="finish" />
</decision-state>
```

**Both configurations can achieve the same navigation result.** If you do not need to store a result or perform extra work, `decision-state` usually communicates the "making a decision" intent more clearly. If the action returns multiple outcomes or needs to store data, `action-state` may fit better.

## 5. Comparing by Responsibility, Not Just Syntax

| Criterion | `decision-state` | `action-state` |
| --- | --- | --- |
| Primary intent | Choose a branch | Execute an action, then handle its outcome |
| Core syntax | `<if test="..." then="..." else="..."/>` | `<evaluate .../>` and `<transition on="...">` |
| Typical input | Boolean condition from existing state/model | Service/POJO action and context |
| State transition result | Based on `true/false` condition | Based on the action's event ID |
| Storing returned DTO in scope | Not the focus | Natural via `result="flowScope.x"` |
| Calling database or external service | Technically possible, but avoid in predicates | Right place when real operations are needed |
| Handling multiple `Enum` states | Must convert into multiple conditions | Can map enum values directly to transitions |
| Side effects | Should have none | May have side effects, must manage idempotency |
| Readability | High for a single Boolean question | High for an action with outcomes |
| Testability | Test true/false → target | Mock action outcome, data, and side effects |
| Renders a UI? | No | No |
| Ends flow automatically? | No; must transition to an `end-state` | No; must transition to an `end-state` |

**There is no rule that "`decision-state` is faster than `action-state`."** Significant cost usually comes from expressions/services, databases, and networks, not the state type name. Base your choice on responsibility, observability, readability, and testability.

## 6. Understanding Event Mapping in `action-state`

An action typically invokes a Java method via `<evaluate>`. Web Flow converts the action's result into an `Event` to match against `transition` elements.

| Java Return Type | Common Event ID | Example |
| --- | --- | --- |
| `String` | The string content | `"approved"` → `on="approved"` |
| `Boolean` | `yes` for `true`, `no` for `false` | `true` → `on="yes"` |
| `Enum` | Enum constant name | `APPROVED` → `on="APPROVED"` |
| Other types, e.g., DTO | `success` | `OrderReceipt` → `on="success"` |

Enum status example:

```java
package com.example.checkout;

public enum EligibilityStatus {
    APPROVED,
    NEEDS_REVIEW,
    REJECTED
}
```

```xml
<action-state id="checkEligibility">
    <evaluate expression="eligibilityService.assess(draft)" />
    <transition on="APPROVED" to="review" />
    <transition on="NEEDS_REVIEW" to="manualReview" />
    <transition on="REJECTED" to="rejected" />
</action-state>
```

Here, `assess` must adhere to a contract returning `EligibilityStatus` (or a result mapped to the corresponding events). If an enum constant changes in Java, the `on` attributes in XML must be updated too.

### 6.1. Outcome Events Are Not Exceptions

If `eligibilityService.assess(draft)` throws a `SQLException` or network exception, the framework **does not automatically turn it into an `error` event**. A transition `on="error"` only triggers when the action produces an `error` event by contract or an exception handler handles it to produce a matching outcome.

Distinguish:

- **Expected outcome:** application is ineligible → can return `REJECTED`.
- **Technical error:** database unreachable → exception needs logging, retry/rollback/appropriate handler.
- **Invalid form:** validation reports errors in `view-state`, usually staying on the view before ever reaching `checkEligibility`.

### 6.2. Chaining Multiple Actions Inside `action-state`

An `action-state` can contain multiple actions. Per the Spring Web Flow documentation, the engine executes them in order and after **each action** checks whether the outcome matches a transition. When a transition matches, the engine leaves the state and **subsequent actions do not run**.

```xml
<action-state id="prepareData">
    <evaluate expression="dataService.normalize(draft)">
        <attribute name="name" value="normalize" />
    </evaluate>
    <evaluate expression="dataService.loadOptions(draft)"
              result="flowScope.options">
        <attribute name="name" value="loadOptions" />
    </evaluate>

    <transition on="loadOptions.success" to="review" />
</action-state>
```

`name` on each action can be used to qualify the outcome with a scoped name, such as `loadOptions.success`. The example assumes `normalize` succeeds and no transition catches its event; the engine proceeds to run the second action.

This behaves like **Chain of Responsibility**, not a pipeline that always runs every action. When work with side effects must execute within one transaction, it is usually better to group it into **a single service method** with a clear contract rather than relying on a long XML action chain.

## 7. Four Questions to Decide on a State

Before adding a state, answer:

1. **Only need to check existing data?** Prefer `decision-state` with a pure Boolean condition.
2. **Need to invoke an operation to create/modify data?** Use `action-state` or an action on the appropriate transition.
3. **Need to store a DTO and then branch on a property of that DTO?** Combine `action-state` to compute/store and `decision-state` to decide.
4. **Only need to switch pages when the user clicks a button?** Use `view-state` directly with `transition on="event"`, without adding an intermediate state.

```mermaid
flowchart TD
    A["New requirement"] --> B{"Handling a form event?"}
    B -->|"Yes, navigation only"| V["view-state transition"]
    B -->|"No / after transition"| C{"Need to run an operation or store a result?"}
    C -->|"No, Boolean only"| D["decision-state"]
    C -->|"Yes"| E{"Need to branch on a DTO?"}
    E -->|"No, use action outcome"| F["action-state"]
    E -->|"Yes"| G["action-state → decision-state"]
```

This is a **decision aid**, not a parser-enforced rule. You may choose a different architecture when domain logic is complex, as long as the choice has a clear rationale and is tested.

### 7.1. Example Requiring Only Branching

```xml
<view-state id="choosePlan" model="draft">
    <transition on="next" to="routePlan" />
</view-state>

<decision-state id="routePlan">
    <if test="draft.isBusinessPlan()"
        then="businessDetails"
        else="personalDetails" />
</decision-state>
```

This is a good fit for `decision-state` because no service with side effects needs to be called and it only reads a property of a bound/validated model.

### 7.2. Example Requiring Work to Be Done

```xml
<action-state id="reserveInventory">
    <evaluate expression="inventoryService.reserve(draft, operationKey)" />
    <transition on="RESERVED" to="payment" />
    <transition on="OUT_OF_STOCK" to="outOfStock" />
</action-state>
```

Here `reserve(...)` must return the `RESERVED`/`OUT_OF_STOCK` enum or a result converted to the corresponding event. That is a **business operation**, not something to hide inside `<if test="...">`.

`operationKey` is a server-generated business idempotency key, not a Web Flow execution key.

## 8. Complete Example: Checkout with Both Decision and Action

Suppose an e-commerce application supports **store pickup** or **delivery**. When the user submits the cart:

- If delivery is needed, calculate a delivery quote and store it in `flowScope`.
- If store pickup is chosen, skip the delivery fee calculation step.
- The user reviews all information.
- Upon confirmation, a service creates the order and returns a receipt, then ends the flow.
- The user can go back and edit the draft before confirming.

Diagram:

```mermaid
stateDiagram-v2
    [*] --> cart
    cart --> routeDelivery: next
    routeDelivery --> calculateDeliveryQuote: requiresDelivery = true
    routeDelivery --> review: requiresDelivery = false
    calculateDeliveryQuote --> review: success
    review --> cart: back
    review --> submitOrder: confirm
    submitOrder --> finished: success
    cart --> cancelled: cancel
    finished --> [*]
    cancelled --> [*]
```

### 8.1. XML Flow Definition

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <!-- Per-execution DTO. -->
    <var name="draft" class="com.example.checkout.CheckoutDraft" />

    <on-start>
        <!-- Business key stable across the same order-creation intent. -->
        <evaluate expression="checkoutService.createOperationKey()"
                  result="flowScope.operationKey" />
    </on-start>

    <view-state id="cart" model="draft" view="checkout/cart">
        <transition on="next" to="routeDelivery" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <!-- Branching rule: does not write the order itself. -->
    <decision-state id="routeDelivery">
        <if test="draft.requiresDelivery()"
            then="calculateDeliveryQuote"
            else="review" />
    </decision-state>

    <!-- Produces data for the review step. -->
    <action-state id="calculateDeliveryQuote">
        <evaluate expression="deliveryService.quote(draft)"
                  result="flowScope.deliveryQuote" />
        <transition on="success" to="review" />
    </action-state>

    <view-state id="review" view="checkout/review">
        <transition on="back" to="cart" />
        <transition on="confirm" to="submitOrder"
                    history="invalidate" />
    </view-state>

    <!-- Operation with side effects: must be idempotent. -->
    <action-state id="submitOrder">
        <evaluate expression="orderService.submit(draft, operationKey)"
                  result="flowScope.receipt" />
        <transition on="success" to="finished" />
    </action-state>

    <end-state id="finished" />
    <end-state id="cancelled" />
</flow>
```

The beans `checkoutService`, `deliveryService`, and `orderService` must exist in the Spring application context. `CheckoutDraft` is an application JavaBean with the properties required for form binding, validation, and the `requiresDelivery()` method.

**Scope of illustration:** `finished` here only marks the end of the state machine; configuring the receipt page, post-completion redirect, and real business logic must be built separately. Prices/promotions must be re-verified by the service at submission time; never trust a client-submitted `deliveryQuote` or total amount.

### 8.2. Java Domain Model and Supporting Service

```java
package com.example.checkout;

import java.io.Serializable;

public class CheckoutDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String deliveryMethod; // "DELIVERY" or "PICKUP"
    private String recipientName;

    public boolean requiresDelivery() {
        return "DELIVERY".equals(deliveryMethod);
    }

    public String getDeliveryMethod() {
        return deliveryMethod;
    }

    public void setDeliveryMethod(String deliveryMethod) {
        this.deliveryMethod = deliveryMethod;
    }

    public String getRecipientName() {
        return recipientName;
    }

    public void setRecipientName(String recipientName) {
        this.recipientName = recipientName;
    }
}
```

This is a simplified model to illustrate routing. In a real application, use an enum bound via a converter, apply appropriate constraints, validate input data, and accept only server-supported options.

```java
package com.example.checkout;

import java.math.BigDecimal;
import org.springframework.stereotype.Service;

@Service
public class DeliveryService {

    public DeliveryQuote quote(CheckoutDraft draft) {
        // Illustrative example; real pricing formula required.
        return new DeliveryQuote(new BigDecimal("30000"));
    }
}
```

`DeliveryQuote` is an application-defined DTO, for example having a `BigDecimal` property `fee`, a getter, and serializability if the repository requires snapshots. `orderService.submit(...)` must be implemented with appropriate transactions/idempotency; it is not a built-in Web Flow API.

### 8.3. What Happens When the User Changes the Delivery Method?

If the user initially selected **delivery**, `flowScope.deliveryQuote` is created. When they go back to `cart` and switch to **store pickup**, the flow skips `calculateDeliveryQuote`. **The old quote value may still remain in `flowScope`**; `decision-state` does not clear it automatically.

That is why:

- The `review` view must rely on `draft.requiresDelivery()` when displaying fees.
- The submit service must calculate/verify the actual fee itself instead of blindly trusting a stale `deliveryQuote`.
- If you want to remove leftover data, add an explicit step to update/clear the quote, such as in an action or transition with the proper scope.
- Write a test for the path **delivery → back → store pickup**.

This example shows that `decision-state` only selects a branch; **managing data consistency** still belongs to actions, services, and models.

## 9. Combined Pattern: Execute First, Decide Later

Some decisions cannot be made from existing data because an external service must be called. For example: evaluating registration eligibility based on current account information.

Instead of hiding the service call inside `test`, split it into two steps:

```xml
<action-state id="loadEligibility">
    <evaluate expression="eligibilityService.assess(draft)"
              result="flowScope.assessment" />
    <transition on="success" to="routeEligibility" />
</action-state>

<decision-state id="routeEligibility">
    <if test="assessment.approved"
        then="review"
        else="notEligible" />
</decision-state>
```

This pattern has three benefits:

1. `loadEligibility` clearly shows where the external service is called and where data is stored.
2. `routeEligibility` only reads the computed result, with no side effects.
3. In tests, you can verify independently: was the service called exactly once, and where does `approved=true/false` route?

**Note:** If `eligibilityService.assess(...)` returns a DTO, the action event is typically `success`; technical errors throw separate exceptions and need separate handling paths. `assessment.approved` is a Boolean property that the DTO must provide.

### When Is Splitting into Two States Unnecessary?

If the action returns an `APPROVED`/`REJECTED` enum and **you do not need to store a DTO**, a single `action-state` with two transitions can be clearer:

```xml
<action-state id="assessEligibility">
    <evaluate expression="eligibilityService.assessStatus(draft)" />
    <transition on="APPROVED" to="review" />
    <transition on="REJECTED" to="notEligible" />
</action-state>
```

Do not add a `decision-state` just to follow a "pattern" when it adds no clarity.

## 10. Where Do `view-state`, Form Binding, and Validation Fit?

A common architectural mistake is transitioning to a `decision-state` before **form data is bound and validated**. If `test` reads a stale or invalid model, the branch can be wrong.

Suppose the user selects a delivery method in a form. The standard flow is usually:

```text
User POST event=next
    → view-state cart: bind field deliveryMethod
    → validate draft
    → if valid: transition to routeDelivery
    → decision-state reads draft.requiresDelivery()
    → action-state calculates quote or goes to review
```

If binding/validation fails, Web Flow typically **stays on the `view-state`** and displays errors. `routeDelivery` and `calculateDeliveryQuote` are not necessarily executed yet.

Example:

```xml
<view-state id="cart" model="draft">
    <binder>
        <binding property="deliveryMethod" required="true" />
        <binding property="recipientName" required="true" />
    </binder>
    <transition on="next" to="routeDelivery" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

`bind="false"` on the `cancel` transition keeps cancellation from being blocked by invalid input. If the user has a `back` event, you can use `validate="false"` depending on business requirements.

**Decision/action-states are not a replacement for all validators.** A domain service may enforce business rules at submission time; routine form validation belongs on the corresponding state to return errors to the user.

## 11. Scopes, Execution, and Data Correctness

In a multi-step flow, scope selection determines which states have access to which data:

| Scope | Lifecycle | Example |
| --- | --- | --- |
| `requestScope` | A single request | Temporary data for one processing cycle |
| `viewScope` | Current `view-state` | List of options loaded for a page |
| `flashScope` | Short-lived data across renders per Web Flow rules | Success/failure flash messages |
| `flowScope` | Within the current flow | `draft`, `assessment`, `deliveryQuote` |
| `conversationScope` | Across root flow and subflows in the conversation | Context shared across sub-processes |

An `action-state` can assign a result:

```xml
<evaluate expression="deliveryService.quote(draft)"
          result="flowScope.deliveryQuote" />
```

A `decision-state` can then read this data:

```xml
<decision-state id="checkQuote">
    <if test="deliveryQuote.fee.signum() > 0"
        then="reviewWithFee"
        else="reviewFreeDelivery" />
</decision-state>
```

This example assumes `DeliveryQuote` has a `BigDecimal` property `fee` and the object was created before entering `checkQuote`. If `deliveryQuote` is `null` or missing, the expression may fail; ensure every path into the state provides the required data.

**Do not store per-user state in singleton Spring beans.** Services should be stateless or manage state safely; per-execution data belongs in Web Flow scopes or business persistence. If the repository snapshots/serializes executions, DTOs must be reasonably sized and compatible with the storage mechanism.

## 12. Error Branching: Business Outcomes Are Not Exceptions

An action `paymentService.charge(...)` can produce three kinds of results:

- **Success:** payment confirmed.
- **Business rejection:** insufficient limit, blocked payment method.
- **System error:** timeout, interrupted connection, unresponsive backend.

Only the first two should be modeled as **intentional business outcomes**, such as `APPROVED` and `DECLINED`. A timeout does not mean payment failed: the provider may have processed it successfully while the response was lost.

```xml
<action-state id="authorizePayment">
    <evaluate expression="paymentService.authorize(draft, operationKey)" />
    <transition on="APPROVED" to="paymentComplete" />
    <transition on="DECLINED" to="changePaymentMethod" />
</action-state>
```

If the service can return `PENDING`, you must also handle that outcome or a concrete recovery mechanism. When the service throws an exception, you need an exception handler, conditional retry, or a screen instructing the user to check transaction status.

### 12.1. Why Not Call Payment Inside `decision-state`?

A snippet like:

```xml
<decision-state id="shouldFinish">
    <if test="paymentService.authorize(draft, operationKey)"
        then="finished"
        else="paymentRejected" />
</decision-state>
```

can mislead readers into thinking `authorize` is a side-effect-free predicate, when in reality it calls a payment gateway. Re-entering the state, restoring a snapshot, or retrying can trigger a new charge if the service is not idempotent.

**Place operations in an `action-state` to express intent accurately**, and handle concurrency/idempotency at the service/database/gateway level. `action-state` itself **does not** guarantee exactly-once execution.

### 12.2. Using `decision-state` for Normalized Errors

If an action returns a `PaymentAssessment` with no side effects in the subsequent step, having a `decision-state` read the result to pick a branch is reasonable:

```xml
<action-state id="loadPaymentAssessment">
    <evaluate expression="paymentService.assess(draft)"
              result="flowScope.paymentAssessment" />
    <transition on="success" to="routePaymentAssessment" />
</action-state>

<decision-state id="routePaymentAssessment">
    <if test="paymentAssessment.approved"
        then="paymentOptions"
        else="paymentUnavailable" />
</decision-state>
```

Do not use the name `approved` to claim money has already been charged; it is only an assessment of payment eligibility before a charge command is issued.

## 13. `end-state`, Subflows, and Ending the Journey

Neither `decision-state` nor `action-state` **automatically terminates a flow**. To finish the journey, transition to an `end-state`:

```xml
<decision-state id="hasMoreQuestions">
    <if test="interview.moreAnswersNeeded()"
        then="answerQuestions"
        else="finished" />
</decision-state>

<end-state id="finished" />
```

Upon reaching `finished`, the flow ends and returns an outcome. If the flow is running as a **subflow**, the outcome can be handled by the parent flow via transitions on `subflow-state`:

```xml
<subflow-state id="collectAddress" subflow="addressFlow">
    <transition on="addressSaved" to="reviewOrder" />
    <transition on="cancelled" to="cart" />
</subflow-state>
```

Here `addressSaved` and `cancelled` are outcomes of `addressFlow`, not Boolean tests of a parent-level `decision-state`.

Do not leave a view named `finished` without a corresponding `end-state` if the intent is to **terminate the execution**. To render a success page after the flow ends, design accordingly with handlers, redirects/outcomes, and durable business data; do not expect `flowScope` of a terminated execution to persist forever.

## 14. Spring MVC Integration: Where Events Arrive Is Not Where Routes Are Decided

An HTTP request reaches the flow through `DispatcherServlet`, typically routed into `FlowExecutor` by `FlowHandlerMapping` and `FlowHandlerAdapter`. The executor resumes or launches a `FlowExecution`, while the **definition** decides the path through decision/action states.

```mermaid
sequenceDiagram
    actor U as User
    participant MVC as Spring MVC
    participant WF as Web Flow executor
    participant V as view-state
    participant D as decision-state
    participant A as action-state
    participant S as Spring service

    U->>MVC: POST event=next
    MVC->>WF: resume execution
    WF->>V: bind / validate form
    V->>D: transition to routeDelivery
    D->>D: requiresDelivery?
    alt Delivery needed
        D->>A: calculateDeliveryQuote
        A->>S: quote(draft)
        S-->>A: DeliveryQuote
        A->>WF: flowScope.deliveryQuote, success
    else No delivery
        D->>WF: review
    end
    WF-->>MVC: view-state review
    MVC-->>U: render or redirect to review
```

**You do not need a separate Spring MVC `@PostMapping` for each `decision-state`.** Intermediate states are internal to Web Flow; HTTP mappings specify entry points/flow handlers. This is a major benefit of the framework when building multi-step wizards.

### When Must Requests/Sessions Be Checked?

- The user sends an event that does not exist in the current state.
- An old execution key is used after browser Back/Refresh.
- The session expires before an action or decision runs.
- Two tabs submit the `confirm` event simultaneously.

In these scenarios, routing may not run as expected or a service may be called again. Test repository/history policies and protect business operations; switching `decision-state` to `action-state` **does not fix** session/concurrency issues by itself.

## 15. Testing by Responsibility

### 15.1. Testing `decision-state`

For `routeDelivery`, the necessary test cases:

| `draft` Data | Condition | Expected State |
| --- | --- | --- |
| `deliveryMethod=DELIVERY` | `requiresDelivery() = true` | `calculateDeliveryQuote` |
| `deliveryMethod=PICKUP` | `requiresDelivery() = false` | `review` |
| Missing/invalid data | Validation in `cart` fails | Stays on `cart` and shows errors |
| Model changed after going back | Condition re-evaluated from new data | Branch matching new data |

For pure predicates, unit-testing the domain method `requiresDelivery()` separately is fast and stable. Web Flow tests should verify actual transitions to catch wrong `then/else` or wrong state IDs.

### 15.2. Testing `action-state`

For `calculateDeliveryQuote` and `submitOrder`:

| Scenario | What to Verify |
| --- | --- |
| Service returns DTO | `result` stores the right object in `flowScope` |
| Service returns Enum | `transition on` matches enum name |
| Service returns `Boolean` | Route uses `yes/no`, not mistakenly `true/false` |
| Service throws exception | Does not unexpectedly turn into an `error` event |
| Service creates data | Writes only once per operation key even if event is retried |
| Action has multiple steps | Runs in order and stops when an outcome matches a transition |
| Old execution snapshot | Side effects do not repeat on resume/retry |

Use the version-appropriate Spring Web Flow testing support (such as XML flow test classes) to start the flow, signal events, and assert the current state. Mock services to return controlled outcomes, while also having integration tests with repositories and a database for operations with side effects.

Test-goal pseudocode:

```java
// Pseudocode: flowTestHarness is a project-built fixture.
flowTestHarness.startFlow("checkout", validDraft);

flowTestHarness.signalEvent("next");
flowTestHarness.assertCurrentState("review");
flowTestHarness.assertFlowScopeContains("deliveryQuote");
```

This is **illustrative pseudocode** because `flowTestHarness` methods are not built-in Spring Web Flow APIs. Use the real test fixture of your running version or `RequestContext`/`FlowExecution` provided by test support.

### 15.3. End-to-End Sequence Testing

For checkout, test at least:

1. Start the flow, submit valid `next`, branch without delivery to `review`.
2. Choose delivery, calculate quote once, and display it on `review`.
3. Go back and change delivery method, ensuring the stale quote is not used as required data.
4. Submit invalid data, ensuring it does not reach decision/action-states and does not save an order.
5. Confirm from `review`, create the order, and terminate at `finished`.
6. Try resending the same event or using an old key; verify the service does not create duplicate orders.
7. Simulate network loss or timeout in the service; verify the UI has a recovery path and does not blindly retry an uncertain state.
8. Run the flow as a subflow and verify the parent handles the end outcome properly.

## 16. Common Mistakes and How to Fix Them

| Mistake | Consequence | Design to Consider |
| --- | --- | --- |
| Using `decision-state` to charge payment | Side effects hidden inside condition | `action-state` calling an idempotent service |
| Using `action-state` just to check `isBusiness()` | Verbose config, must map `yes/no` | `decision-state` with `if/else` |
| Expecting an action returning `Boolean true` to trigger `on="success"` | No matching transition | Use `on="yes"` or change return type |
| Expecting a returned DTO to act as the event ID | Misunderstands `success` mapping | Assign DTO to scope, use `on="success"` |
| Writing `on="error"` expecting to catch all exceptions | Errors can still propagate | Exception handler / explicit outcome contract |
| Calling a service with side effects in `if test` | Risk of retries repeating side effects | Separate action and operation idempotency |
| Reading an unbound/unvalidated property | Picks wrong branch | Place decision after a valid view transition |
| Accessing `viewScope` from an `action-state` | Scope does not exist with expected lifecycle | Write to `flowScope` or load in `view-state` |
| Confusing `end-state` with `view-state` | Execution does not terminate as intended | Transition explicitly to `end-state` |
| Multiple actions in `action-state` expecting all always run | An action outcome can end the chain early | Test order, group transaction in service |
| Relying on execution key to prevent duplicates | Key can change across snapshots/flows | Use dedicated operation key and unique constraint |
| Copying 2.x XML into a Jakarta/Spring 6 project | API and config conflicts | Check version, API signatures, and XSD for the project |

## 17. Selection Checklist and Exercises

Before committing a new state:

1. Write a one-sentence responsibility description, e.g., "**decide whether delivery is needed**" or "**create order and receive receipt**".
2. Determine whether inputs already exist or require calling a service.
3. If it is purely a Boolean decision, prefer `decision-state`.
4. If an action must be executed or a return value stored, prefer `action-state`.
5. If an action produces a DTO and you route on that DTO, consider splitting **action → decision**.
6. Verify the mapping from Java return type to event ID when using `action-state`.
7. Distinguish business outcomes from technical exceptions.
8. Verify binding/validation before routing; use the appropriate scope for intermediate data.
9. Place operations with side effects in services with transactions, authorization, and idempotency.
10. Test valid paths, invalid paths, retries, browser history, and flow termination.

### Self-Practice Questions

1. When does `decision-state` communicate intent better than `action-state`, even though both can check a Boolean?
2. Is `<if test="draft.requiresDelivery()" then="A" else="B"/>` equivalent to an `action-state` receiving a Boolean with two `yes/no` transitions?
3. Why should you not call `paymentService.charge(...)` directly inside `test`?
4. If an action returns `Enum APPROVED`, should you use `on="APPROVED"` or `on="success"`?
5. If an action returns `DeliveryQuote` and it needs to be displayed in the next view, how should `result` be configured?
6. Does an `action-state` with two `evaluate` elements always run both?
7. When should `loadEligibility` and `routeEligibility` be split into two states?
8. Can a binding error on `cart` prevent `routeDelivery` from executing?
9. Why can `flowScope.deliveryQuote` become stale when a user goes back and edits their selection?
10. If a service throws an exception, does Web Flow automatically generate an `error` event?
11. What is the difference between transitioning to an `end-state` versus transitioning to a `view-state` with a similar ID name?
12. What must be tested when an event with side effects is resubmitted from browser history?

## References

- [Spring Web Flow 3.0.0 Reference Guide — Executing Actions](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_executing_actions)
- [Spring Web Flow 3.0.0 Reference Guide — Defining Action States](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_defining_action_states)
- [Spring Web Flow 3.0.0 Reference Guide — Defining Decision States](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_defining_decision_states)
- [Spring Web Flow 3.0.0 Reference Guide — Action Outcome Event Mappings](https://docs.spring.io/spring-webflow/docs/3.0.0/reference/#_action_outcome_event_mappings)
- [Spring Web Flow 3.0.1 Javadoc — DecisionState](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/DecisionState.html)
- [Spring Web Flow 3.0.1 Javadoc — ActionState](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/ActionState.html)

These examples illustrate common Spring Web Flow 3.x architecture and syntax. Before using them in a real application, verify your project's dependencies, Spring Framework/Web Flow versions, XSD, view resolver, Bean Validation, repositories, and specific business APIs.
