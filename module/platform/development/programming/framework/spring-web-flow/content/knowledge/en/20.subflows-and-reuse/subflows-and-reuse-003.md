# Passing Inputs from Parent Flow to Child Flow

In **Spring Web Flow**, a long web journey can be split into multiple smaller **flows**. The parent flow orchestrates the main steps, while a child flow handles a reusable process, such as verifying a shipping address, checking registration eligibility, or confirming payment details. When the parent flow reaches a `subflow-state`, it needs to pass the data that the child flow must know in order to begin its work.

The topic **Passing Inputs from Parent Flow to Child Flow** in the **Subflows and Reuse** chapter focuses on the data contract at this boundary: where the parent flow gets values, how `<input>` is declared, how the child flow receives data, where missing or wrong-typed input errors are handled, and how to test the data handoff.

Clear input design lets Spring Web Flow model journeys through **states, events, transitions, and subflows** without scattering navigation logic into Spring MVC controllers. It also helps manage binding, validation, scopes, and recovery steps when the user goes back or a service fails.

## 1. Subflow Inputs Are a Contract Between Two Flows

Suppose an ordering system has a `checkout` flow and a separate `shippingVerification` flow to check delivery eligibility. The parent flow has already collected the delivery region code, postal code, and item quantity. The child flow needs those three pieces of information to evaluate eligibility, without needing to know which bean the parent flow stores them in.

```mermaid
flowchart TD
    A["Parent flow: checkout<br/>view-state editShipping"] -->|"event verify"| B["subflow-state verifyShipping"]
    B -->|"input regionCode, postalCode, quantity"| C["Child flow: shippingVerification"]
    C --> D["action-state checkShipping"]
    D --> E{"Check result"}
    E -->|"eligible"| F["view-state confirmShipping"]
    E -->|"rejected"| G["end-state rejected"]
    F -->|"accept"| H["end-state accepted"]
    H -->|"outcome accepted"| I["Parent flow: reviewOrder"]
    G -->|"outcome rejected"| A
```

The diagram contains three different kinds of names:

| Name | Role | Example |
| --- | --- | --- |
| Calling state in parent flow | Where running the child flow is triggered | `verifyShipping` |
| Child flow ID | Definition looked up by Web Flow in the flow registry | `shippingVerification` |
| Input names | Data fields exchanged between the two flows | `regionCode`, `postalCode`, `quantity` |

**The parent flow decides what values to pass; the child flow decides which data is required and how to use it.** Both sides must agree on the name, type, and semantics of each input.

## 2. Syntax for Passing Inputs Directly in subflow-state

A minimal parent flow configuration:

```xml
<subflow-state id="verifyShipping" subflow="shippingVerification">
    <input name="regionCode"
           value="flowScope.checkoutForm.regionCode" />
    <input name="postalCode"
           value="flowScope.checkoutForm.postalCode" />
    <input name="quantity"
           value="flowScope.checkoutForm.quantity" />

    <transition on="accepted" to="reviewOrder" />
    <transition on="rejected" to="editShipping" />
</subflow-state>
```

Explanation:

- `subflow-state` is a state of the **parent flow**; the `subflow` attribute references the ID of another flow definition.
- Each `<input>` inside this state specifies the **child-side input name** via `name`.
- The `value` attribute is an expression evaluated in the **parent flow's context** when launching the child flow, such as reading a property of an object in `flowScope`.
- The `transition` elements on `subflow-state` handle **outcomes when the child flow finishes**, not input type conversion results.

For example, the expression `flowScope.checkoutForm.quantity` is evaluated in the parent flow and may yield an `Integer` object. It is passed to the child flow under the name `quantity`. Inside the child flow, an object or variable in the parent's `flowScope` does not automatically appear under the same name; input declarations are required to receive the data.

Note: `<input>` inside `subflow-state` is responsible for **mapping data between the two flows**. It differs from `<input>` declared at the child flow root, which describes the **input contract accepted by the child flow**.

## 3. Declaring Inputs on the Child Flow Side

At the top of the `shippingVerification` child flow definition, declare:

```xml
<input name="regionCode"
       type="java.lang.String"
       required="true" />

<input name="postalCode"
       type="java.lang.String"
       required="true" />

<input name="quantity"
       type="java.lang.Integer"
       required="true" />
```

These three declarations specify:

| Attribute | Meaning |
| --- | --- |
| `name` | Input name expected by the child flow; must match `name` on the parent side |
| `type` | Expected Java type of the data when the child flow starts |
| `required="true"` | Requires the caller to provide the corresponding input |

In Spring Web Flow 2.x's standard input mapping behavior, input values are placed into flow scope when the child flow starts. Therefore, states and expressions in the child flow can access `flowScope.regionCode`, `flowScope.postalCode`, and `flowScope.quantity`.

**`required` and `type` are input-boundary constraints; they do not replace business validation.** For instance, `quantity = -3` is still a valid `Integer` by type; the child flow's service must check whether that quantity is allowed for delivery. Similarly, a postal code string may be passed with the right type yet still lie outside the serviceable area.

### Comparing Both Sides

```text
Parent flow                            Child flow
---------------------------------------------------------------
<input name="regionCode"              <input name="regionCode"
       value="...regionCode" />               type="String" .../>

<input name="postalCode"              <input name="postalCode"
       value="...postalCode" />               type="String" .../>

<input name="quantity"                <input name="quantity"
       value="...quantity" />                 type="Integer" .../>
```

`name` on the parent side provides the **key** for the outbound input and does not have to match the property name referenced in `value`. For instance, if the parent's form has a `deliveryZone` property, you can still write `name="regionCode" value="flowScope.checkoutForm.deliveryZone"` to keep the child flow's contract stable.

## 4. Complete Example: Passing Shipping Data from Checkout

Suppose the application's form model has three fields:

```java
package com.example.checkout;

import java.io.Serializable;

public class CheckoutForm implements Serializable {
    private String regionCode;
    private String postalCode;
    private Integer quantity;

    public String getRegionCode() {
        return regionCode;
    }

    public void setRegionCode(String regionCode) {
        this.regionCode = regionCode;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }

    public Integer getQuantity() {
        return quantity;
    }

    public void setQuantity(Integer quantity) {
        this.quantity = quantity;
    }
}
```

This is an illustrative form model: a real application needs its own validator, view templates, and corresponding business services.

### 4.1. Parent Flow Definition: checkout.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="checkoutForm" class="com.example.checkout.CheckoutForm" />

    <view-state id="editShipping"
                view="checkout/shipping"
                model="checkoutForm">
        <binder>
            <binding property="regionCode" required="true" />
            <binding property="postalCode" required="true" />
            <binding property="quantity" required="true" />
        </binder>

        <transition on="verify" to="verifyShipping" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <subflow-state id="verifyShipping" subflow="shippingVerification">
        <input name="regionCode"
               value="flowScope.checkoutForm.regionCode" />
        <input name="postalCode"
               value="flowScope.checkoutForm.postalCode" />
        <input name="quantity"
               value="flowScope.checkoutForm.quantity" />

        <transition on="accepted" to="reviewOrder" />
        <transition on="rejected" to="editShipping" />
    </subflow-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="edit" to="editShipping" />
        <transition on="finish" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

Notable point: **binding on `editShipping` occurs before transitioning to `verifyShipping` on the `verify` event**, assuming validation and transitions are configured properly. After binding, `checkoutForm.quantity` is an `Integer`, and the input expression passes the already-typed value to the child flow.

To keep the journey safe, the validator for `editShipping` should verify that the region code is non-blank, the postal code matches a valid format, and the quantity is greater than 0. Defining `required="true"` on the binder does not cover all content constraints on its own.

### 4.2. Child Flow Definition: shippingVerification.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="regionCode" type="java.lang.String" required="true" />
    <input name="postalCode" type="java.lang.String" required="true" />
    <input name="quantity" type="java.lang.Integer" required="true" />

    <on-start>
        <evaluate
            expression="shippingCheckService.check(
                flowScope.regionCode,
                flowScope.postalCode,
                flowScope.quantity)"
            result="flowScope.shippingCheck" />
    </on-start>

    <decision-state id="routeCheck">
        <if test="flowScope.shippingCheck.eligible"
            then="confirmShipping"
            else="rejected" />
    </decision-state>

    <view-state id="confirmShipping" view="shipping/confirm">
        <transition on="accept" to="accepted" />
        <transition on="change" to="rejected" />
    </view-state>

    <end-state id="accepted" />
    <end-state id="rejected" />
</flow>
```

The example assumes Spring bean `shippingCheckService` provides a `check(String regionCode, String postalCode, Integer quantity)` method returning an object with a boolean `eligible` property. In a real application, the service must handle nonexistent region codes, authorization, and network or business data errors.

The child flow uses all three values immediately in `<on-start>`. This illustrates when inputs have already been mapped into the child flow: when startup steps of the child flow need data, they read the declared inputs from **the child flow's own** `flowScope`.

When the `accepted` or `rejected` outcome is emitted from an end-state, the parent flow selects the matching transition. **An outcome is a result flowing back up to the parent flow**; it is not an input. If the child flow needs to send back additional data such as shipping fees or normalized codes, design a dedicated **output mapping**; the examples here focus only on passing inputs from parent to child.

## 5. When Are Inputs Evaluated?

Do not treat `<input value="...">` as a continuously updating live data binding. The `value` expression is evaluated when the parent flow **enters the subflow-state to start the child flow**.

Consider this sequence:

```text
Request 1:
  editShipping, quantity = 2
  event verify
     → bind checkoutForm.quantity = Integer(2)
     → enter verifyShipping
     → input quantity = 2
     → start shippingVerification

Request 2:
  inside the child flow, user selects change
     → subflow ends with rejected
     → parent flow returns to editShipping

Request 3:
  user edits quantity = 5
  event verify
     → bind checkoutForm.quantity = Integer(5)
     → re-enter verifyShipping
     → input quantity = 5
```

Re-entering `subflow-state` triggers **a fresh input pass** using the current values in the parent flow. If the parent flow changed its model but left a previously computed value cached in scope without updating it, the input could be stale. Therefore, results depending on address, quantity, or delivery options must be recomputed whenever the source data changes.

**No new HTTP request is required solely to pass inputs.** Automatic states can continue executing within the same processing turn. When the child flow encounters a `view-state`, execution pauses to wait for interaction through Web Flow's request/session mechanism.

## 6. Which Scope Should Passed Values Come From?

On the parent flow side, `value` can read any valid variables in the flow's expression context. The common and clearest choice is to pass well-defined data from `flowScope`:

```xml
<input name="quantity"
       value="flowScope.checkoutForm.quantity" />
```

| Parent Storage Location | When Should You Pass from Here? | Things to Watch Out For |
| --- | --- | --- |
| `flowScope` | Model or results collected across multiple steps | Best fit for multi-request journey data |
| `viewScope` | Value specific to the currently active view-state | Must consider view exit timing and view-scope lifecycle |
| `requestScope` | Temporary information within the current request | Do not rely on old request data on later resumes |
| `flashScope` | Short-lived values, typically for notifications | Unsuitable as primary business data storage |
| `conversationScope` | Data shared across the conversation and related subflows | Easily creates implicit coupling; use only with clear justification |

**The child flow has its own `flowScope`.** When the subflow receives `regionCode` into `flowScope.regionCode`, that is data mapped into its own context. Even though the parent flow has `flowScope.checkoutForm`, the child flow should not rely on accessing that object directly if the contract only asks for three fields.

Distinguish **separate scopes** from **object copying**. If an input is a mutable Java object, passing a reference can allow both sides to observe mutations on the same object in some configurations. `<input>` does not automatically guarantee a deep copy. For critical data, prefer immutable value objects or create an appropriate DTO/copy before passing; test under your active execution storage strategy.

## 7. Data Types, Conversion, and Missing Values

When the parent flow holds `quantity` as an `Integer` and the child flow declares `type="java.lang.Integer"`, both sides agree on the type and avoid re-parsing strings. If the parent passes the string `"5"` while the child requires an integer, it may rely on Spring Binding/Web Flow conversion if configured, but it is better to **normalize data at the input step** and pass properly typed values.

| Parent Value | Child Declaration | Outcome to Design / Test |
| --- | --- | --- |
| `Integer(5)` | `Integer`, required | Correct type, usable at startup |
| `"5"` | `Integer`, required | May require conversion; depends on conversion service and configuration |
| `"abc"` | `Integer`, required | Input conversion error; do not substitute a fake value |
| `null` or omitted | `Integer`, required | Input violates contract; explicit error handling needed |
| `null` or omitted | Optional input | Child flow must define behavior when value is absent |
| `-5` | `Integer`, required | Valid type but invalid business value; validation required |

An optional input can be declared without `required="true"`, but missing a value **does not turn it into a business-meaningful default**. If the child flow accepts an optional `promoCode`, the service must handle the absent value or the flow must establish a default according to explicit rules.

**Input mapping failure is not the same as the `rejected` outcome.** If the child flow fails to start due to a missing required input or a conversion error, it may fail during flow startup before ever reaching the `rejected` end-state. The parent flow's `on="rejected"` transition only handles outcomes **actually emitted** by the child flow; it does not automatically catch all exceptions.

### Data Formatting

Strings such as delivery date `25/12/2026` or amount `1.250,50` depend on locale and formatting conventions. Convert them into `LocalDate`, `BigDecimal`, or an appropriate business type at the form/binding boundary, then pass **typed objects** to the child flow. Do not rely on each subflow guessing formats from server locale settings.

For Java Time types and custom value objects, default conversion support varies by Web Flow version and `ConversionService`. When registering converters, distinguish Spring Core/MVC's `org.springframework.core.convert.ConversionService` from `org.springframework.binding.convert.service.ConversionService` in Spring Web Flow versions using Spring Binding.

## 8. Should Validation Happen in the Parent Flow or the Child Flow?

**Both sides should validate different conditions according to their responsibilities.** The parent flow validates data entered on its own forms; the child flow validates its input contract and conditions specific to the reusable process.

In our example:

- At the parent flow's `editShipping`: ensure `quantity` is a positive integer, and `regionCode` and `postalCode` have valid basic formatting.
- When receiving child flow inputs: ensure the three required inputs are present and have the types the child expects.
- At `shippingCheckService`: validate delivery zone, quantity, service availability, and active business data.
- Before performing write operations: the service continues checking authorization and business invariants, because data can change between requests.

```mermaid
flowchart TD
    A["Parent view-state<br/>receives form"] --> B["Binding + validation<br/>on user data"]
    B -->|"invalid"| C["Stay on parent form<br/>display errors"]
    B -->|"valid"| D["subflow-state<br/>evaluates inputs"]
    D --> E["Child flow<br/>checks inputs and conditions"]
    E -->|"serviceable"| F["accepted"]
    E -->|"unserviceable"| G["rejected"]
    F --> H["Parent flow continues"]
    G --> C
```

This is a logical division of responsibilities; it does not mean the framework automatically triggers every validator just from declaring a model. If using a Spring Validator or Bean Validation, verify how validators are registered and triggered in your actual Web Flow version.

### Events Not Intended to Accept Data

When the user clicks **Cancel** on an incomplete form, the transition can skip binding and validation:

```xml
<transition on="cancel" to="cancelled"
            bind="false" validate="false" />
```

For the `verify` event entering the subflow, however, do not disable validation arbitrarily. If the parent flow lets invalid inputs cross the boundary, the child flow has to handle errors the form should have caught early, making reuse and user error reporting harder.

## 9. Keep Input Data Small and Stable

There are two common ways to pass data:

**Pass each required value individually** (like the three-field example):

```xml
<input name="regionCode" value="flowScope.checkoutForm.regionCode" />
<input name="postalCode" value="flowScope.checkoutForm.postalCode" />
<input name="quantity" value="flowScope.checkoutForm.quantity" />
```

**Pass a dedicated DTO** when several fields belong to one cohesive contract:

```xml
<input name="shippingRequest"
       value="flowScope.shippingRequest" />
```

The child flow can declare:

```xml
<input name="shippingRequest"
       type="com.example.shipping.ShippingRequest"
       required="true" />
```

| Option | Benefits | Drawbacks / Warnings |
| --- | --- | --- |
| Individual primitive/value-object inputs | Transparent contract, low coupling | Many declarations as field count grows |
| Dedicated DTO | Groups related fields, supports contract versioning | Requires managing schema/serialization compatibility |
| Entire entity or session object | Less initial mapping boilerplate | Leaks unnecessary data, couples to caller, mutable-object risks |

**Prefer passing only the values the child flow actually needs.** A shipping verification flow should not have to accept an entire `CheckoutSession` holding payment details or permissions just to check a postal code. If it needs fresh data or permission checks, pass a valid ID and look it up in the service layer under the current user's authorization.

## 10. Passing Inputs Does Not Start a Child Flow Outside the Registry

The `subflow="shippingVerification"` example only works if that flow definition is registered and resolvable at runtime via the appropriate **FlowDefinitionRegistry**.

An explicit registration configuration in Spring Web Flow 2.x style:

```xml
<webflow:flow-registry id="flowRegistry"
                       base-path="/WEB-INF/flows">
    <webflow:flow-location id="checkout"
                           path="checkout/checkout.xml" />
    <webflow:flow-location id="shippingVerification"
                           path="shipping/verification.xml" />
</webflow:flow-registry>
```

This snippet assumes the `webflow` namespace is declared and the resources exist under `/WEB-INF/flows`. When using auto-discovery (`flow-location-pattern`), verify that the registered ID is **truly `shippingVerification`**. The XML filename alone does not prove the child flow's ID.

If the flow registry cannot find the referenced definition, the subflow will not start properly and the inputs have nowhere to go. Therefore, diagnostics should check **subflow ID → registry → resource** before examining input values and child flow services.

### Distinguishing Inputs from Navigation and HTTP Requests

- `subflow="shippingVerification"` is a **flow ID**, not a URL for browser redirection.
- `<input name="regionCode" ... />` is a mapping between two flows, not a mandatory HTTP parameter the browser must submit directly.
- Event `verify` is the signal to leave the parent's view-state and enter the subflow-state.
- Outcomes `accepted` / `rejected` are signals the child flow sends back to the parent flow upon ending.
- `FlowHandlerMapping`, `FlowHandlerAdapter`, and `FlowExecutor` drive requests through Spring MVC; they do not alter the meaning of the input contract between two flows.

## 11. Security and Reliability at the Child Flow Boundary

A child flow can be called from multiple parent flows, so it must not trust that every caller has thoroughly validated its data. Key principles:

1. **Never grant authorization based solely on an input.** Receiving `customerId=42` with the right type does not prove the user is authorized to access customer 42. Access rights must be checked in services or the appropriate security layer.
2. **Restrict HTTP-bindable fields.** Parent forms should use binder whitelists or dedicated form models to prevent requests from mutating fields like `approved`, `paid`, or `role`.
3. **Verify business constraints at execution time.** Inventory, prices, permissions, and delivery availability can change between the input request and the confirmation request.
4. **Be mindful of sensitive data.** Avoid passing passwords, tokens, or unnecessary payment details through `flowScope`/`conversationScope`; execution persistence can retain data longer than a single request.
5. **Do not rely on mutable objects as implicit output channels.** If the child flow mutates a parent object, it becomes hard to tell what the official result is. Design explicit outputs when returning data and test side effects.
6. **Handle retries safely.** Subflows with side effects need service-level transactions/idempotency if users can go back or retry; `subflow-state` alone does not prevent duplicate submissions.

Missing/invalid input errors must be distinguished from business rejections such as out-of-stock items. Do not catch all exceptions and arbitrarily return `accepted` or `rejected`; technical failures need proper recovery policies and observability.

## 12. Testing the Input Contract from Parent to Child

You should have **two testing layers**: testing the child flow with explicit inputs and testing the parent flow traversing the actual `subflow-state`. Service unit tests alone do not prove that `name` and `value` declarations align.

### 12.1. Isolated Child Flow Testing

For `shippingVerification`, launch the child flow in a test environment with a mocked input map:

```text
Given input:
  regionCode  = "HCM"
  postalCode  = "700000"
  quantity    = Integer(3)

When:
  start flow shippingVerification
  shippingCheckService.check(...) returns eligible = true

Then:
  flowScope.regionCode  = "HCM"
  flowScope.postalCode  = "700000"
  flowScope.quantity    = Integer(3)
  active state          = confirmShipping
```

If the service returns `eligible = false`, the child flow must terminate with outcome `rejected`. For missing or wrong-typed inputs, verify that flow startup catches the contract violation rather than the service silently receiving default values.

In Spring Web Flow 2.x versions, test support provides APIs to launch executions with an input map and a mock external context; exact Java signatures depend on the version in use. Mock or fake `shippingCheckService` to test mapping and navigation without depending on live networks or shipping systems.

### 12.2. Parent–Child Integration Testing

An integration test should start at the parent flow's `editShipping`, submit the form, and trigger the `verify` event:

```text
Given:
  flow checkout at editShipping
  checkoutForm.quantity = 2

When:
  submit event verify
  request sends regionCode=HCM
                postalCode=700000
                quantity=5

Then:
  service inside shippingVerification receives:
    regionCode = "HCM"
    postalCode = "700000"
    quantity = Integer(5)
  service does NOT receive old quantity = 2
```

This scenario is critical because it proves **parent form binding updated the model before `<input value="...">` expressions were evaluated**.

| Scenario | Minimum Assertion |
| --- | --- |
| Valid parent form, `verify` event | Correct child flow starts and receives all three inputs |
| User changes quantity from 2 to 5 | Child flow receives 5 on the new invocation |
| Unparseable quantity | Parent flow stays on form; child flow does not start |
| Negative quantity rejected by validator | Parent flow stays on form; child service has not run |
| Caller omits required `regionCode` | Test detects input mapping / startup error |
| Caller passes wrong name `postal_code` | Child flow lacks `postalCode`; test fails clearly |
| Right input name but wrong `quantity` type | Conversion or contract check error occurs |
| Child service accepts | Outcome `accepted` takes parent flow to `reviewOrder` |
| Child service rejects | Outcome `rejected` returns parent flow to `editShipping` |
| Re-running `verify` after editing form | Subflow receives new data, not stale results |
| Request sent with expired execution key | Application handles flow recovery per configuration without leaking data |

For behavioral tests, assert the **current state**, the actual inputs passed to the mocked service, scope data, and **service invocation counts**. When the child flow has a confirmation view, the test should also send the `accept` event and verify the outcome returning to the parent flow.

### 12.3. Testing Through Spring MVC

At the HTTP level, an integration test can start `checkout` via the flow URL, preserve the session/execution key, POST the `verify` event with form fields, and verify that subsequent requests are resumed properly by Web Flow. Participating components typically include `FlowHandlerMapping`, `FlowHandlerAdapter`, `FlowExecutor`, and the `ViewResolver` for the active view.

**There is no need for the browser to call a child flow's URL directly** just to pass inputs. The parent flow starts the child flow within the active execution. HTTP errors like lost session/keys or missing CSRF tokens must be distinguished from input contract errors between two flows.

## 13. Common Errors and How to Diagnose Them

| Symptom | Likely Cause | How to Check |
| --- | --- | --- |
| Subflow fails to start | Wrong `subflow` ID or registry cannot find flow | Check flow ID, registry, and registered resources |
| Child flow reports missing input | Parent `name` does not match child declaration | Match every input name and `required` flag |
| Child flow receives `null` | `value` expression reads wrong property/scope or data wasn't initialized | Inspect parent data before entering `subflow-state` |
| Child flow receives stale value | Parent form didn't bind new value, or parent passes previously cached data | Check event, binding, and when `value` is evaluated |
| Input is valid string but service expects number | `type` contract or converter mismatch | Convert at form boundary, align Java types on both sides |
| Child flow receives object and mutates it unexpectedly | Both sides reference the same mutable object | Use value objects/DTOs or explicit copying |
| Child service is not called | Invalid input, child hasn't reached action-state, or validation blocked transition | Check state, input mapping, and error messages |
| Child flow finishes but parent does not advance | Outcome does not match `subflow-state` transition | Compare `end-state` ID and `on` event |
| Re-entering child flow still shows old results | Dependent data wasn't recomputed or wrong scope was used | Trace fresh invocation and `flowScope` contents |
| Fails only after refresh or Back | Session/execution key and repository strategy differ from assumptions | Test multi-request flow using engine-generated keys |

An effective diagnostic sequence is **check parent state → input expression value → child input contract → startup result → child state/action → outcome back to parent**. Logging sanitized inputs or asserting them in tests quickly pinpoints the failure source.

## 14. Practice Exercise: Same Subflow Receiving Inputs from Two Parent Flows

Build two parent flows, `checkout` and `editProfile`, both using the `shippingVerification` child flow. The two parent flows have different data models:

- `checkout` stores `flowScope.checkoutForm.regionCode` and `flowScope.checkoutForm.postalCode`.
- `editProfile` stores `flowScope.profileForm.deliveryZone` and `flowScope.profileForm.zipCode`.

Requirements:

1. Register `shippingVerification` in the flow registry under a stable ID.
2. Declare three required inputs—`regionCode`, `postalCode`, and `quantity`—in the child flow with proper Java types.
3. In `checkout`, pass all three values from `checkoutForm`.
4. In `editProfile`, map `deliveryZone → regionCode`, `zipCode → postalCode`, and pass a business-meaningful default quantity for this process.
5. Validate the parent form before transitioning to the subflow; do not call the child service when data is invalid.
6. Simulate both `accepted` and `rejected` outcomes; verify each parent returns to its own screen.
7. Test missing values, wrong input names, and incompatible data types.
8. Let the user go back, edit data, and invoke the subflow again; confirm the new inputs are used.
9. If you choose to pass a DTO instead of three separate fields, verify mutable-object side effects and execution storage behavior.

To complete the exercise, do not just verify that a page renders—verify that **the right data crossed the parent–child boundary**, at the right time, with the right type, and on the right execution turn.

Well-designed inputs allow a child flow to operate independently of how the parent flow structures its UI or stores its forms. In **Spring Web Flow**, `<input>` in `subflow-state` passes values evaluated in the parent's context, while `<input>` in the child flow defines the receiving contract. When names, types, validation, and scopes are aligned, multi-step journeys become easy to reuse, offer clear recovery paths, and can be tested both in isolation and end-to-end.
