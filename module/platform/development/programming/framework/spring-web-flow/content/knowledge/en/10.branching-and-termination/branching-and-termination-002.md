# `then`, `else` Branches, and Outcome Coverage Requirements in Spring Web Flow

A registration flow may take the user to a confirmation page if the application meets the criteria and to an edit page if it does not. With **Spring Web Flow (SWF)**, this decision is typically declared in a `decision-state` using `<if test="..." then="..." else="..."/>`. Writing both branches means more than just a conditional statement: each check result must lead to a **valid target state**, and scenarios involving missing data, system errors, and business outcomes with more than two categories must have explicit handling.

This lesson belongs to the **Branching and Termination** chapter, focusing on the semantics of `then` and `else`, outcome coverage requirements, how to chain decisions into a multi-step web journey, and testing methods. The examples use SWF combined with Spring MVC, form binding, validation, flow scope, and end-state; they do not require scattering navigation logic across individual controllers.

## 1. How Do the Two Branches of `<if>` Work?

A `decision-state` is a control state: when the flow enters this state, SWF evaluates the expression in the `test` attribute and immediately transitions to a target state. It **does not render a view** and does not wait for the user to trigger another event.

~~~xml
<decision-state id="checkAge">
    <if test="flowScope.application.age ge 18"
        then="reviewApplication"
        else="ageRestriction" />
</decision-state>
~~~

In the example:

| Attribute | Role | Sample Value |
|---|---|---|
| `id` of `decision-state` | Identifier of the check step | `checkAge` |
| `test` | Conditional expression, expected to produce a Boolean result | `flowScope.application.age ge 18` |
| `then` | Target state ID when `test` returns `true` | `reviewApplication` |
| `else` | Target state ID when `test` returns `false` | `ageRestriction` |

Here, `ge` stands for "greater than or equal" in SpEL expression syntax. Using word operators also avoids having to escape comparison characters in XML.

Read the configuration as a sentence: *When the flow reaches `checkAge`, if age is 18 or older, go to `reviewApplication`; if lower, go to `ageRestriction`.*

### 1.1. Outcome Table That Must Be Considered

| Actual Result When Evaluating `test` | Expected Handling |
|---|---|
| `true` | Transition to the state declared in `then` |
| `false` | Transition to the state declared in `else` |
| Missing or invalid input data | Block at the binding/validation step, or explicitly define that the condition will return `false` |
| Expression accesses a `null` value unsafely | Can cause an expression evaluation error; fix the guard/model |
| Service in `test` throws an exception | Follow the exception handling mechanism; **do not default to `else`** |
| Business outcome has three or more states | Do not silently collapse distinct states into the same Boolean branch if their consequences differ |

**Outcome coverage** here has two layers. At the navigation layer, both `true` and `false` must lead to intentional paths. At the business layer, the system must explicitly decide what to do with missing data, abnormal conditions, and outcomes that cannot be described by a single true/false pair.

### 1.2. `then` and `else` Reference States, Not Data

These two attributes hold **state IDs**, not URLs, arbitrary view names, or form data:

~~~xml
<decision-state id="checkRegion">
    <if test="regionPolicyService.isSupported(flowScope.form.region)"
        then="choosePlan"
        else="unsupportedRegion" />
</decision-state>

<view-state id="choosePlan" view="signup/choose-plan" />
<view-state id="unsupportedRegion" view="signup/unsupported-region" />
~~~

Both `choosePlan` and `unsupportedRegion` must be defined in the appropriate flow. If a target does not exist, the flow definition may be rejected at build time or fail to execute as intended; do not treat target names as paths that the framework will automatically generate.

The values of `then` and `else` do not equate to "success" and "failure" in general. They are merely the Boolean outcomes of a **specific condition**. For example, `test="application.needsReview"` being true might need to route to a pending-review screen, even though the business process is not yet complete.

## 2. How Do Branch Coverage and Journey Coverage Differ?

The `<if>` block itself is very short, yet the two paths of the flow can differ significantly:

~~~mermaid
flowchart TD
    A["Enter application (view-state)"] -->|"next"| B{"checkEligibility (decision-state)"}
    B -->|"test = true / then"| C["reviewApplication (view-state)"]
    B -->|"test = false / else"| D["notEligible (view-state)"]
    C -->|"confirm"| E["submitApplication (action-state)"]
    E -->|"success"| F(["completed (end-state)"])
    E -->|"failure"| G["submissionError (view-state)"]
    D -->|"edit"| A
    G -->|"retry"| E
~~~

A test that only traverses `then` does not prove the flow is correct. For the `else` branch, the user may need an explanation of the reason and a button to go back. After the `then` branch, the action to save the application can still fail and require its own recovery path.

Three verification requirements can be established:

1. **Boolean coverage:** produce data that makes `test` return both `true` and `false`.
2. **Navigation coverage:** each result transitions to the **right state**, without entering an automatic loop or hitting a misconfigured view.
3. **Lifecycle coverage:** valid paths have appropriate ways to continue, go back, cancel, or terminate; execution errors are handled according to a dedicated policy.

During design, build an outcome table before writing XML:

| Decision State | Condition | `then` | `else` | Action After Choosing Branch |
|---|---|---|---|---|
| `checkAge` | Age at least 18? | `reviewApplication` | `ageRestriction` | Review or explain age requirement |
| `checkCountry` | Country supported? | `checkMinimum` | `unsupportedCountry` | Continue checking or let user fix address |
| `checkMinimum` | Order meets minimum value? | `reviewOrder` | `belowMinimum` | Confirm or edit cart |
| `checkConsent` | Terms accepted? | `submitApplication` | `requestConsent` | Save application or request confirmation |

**Do not judge solely by branch names:** a state named `ageRestriction` is the result of an "underage" check, not necessarily an `end-state`. Depending on the business rules, the application may let the user edit their date of birth or may have to stop the journey.

## 3. Explicitly Declare `else` When Designing Navigation

In instructional examples and real configurations, declare **both `then` and `else`** for every check with two possibilities. That way, maintainers reading the flow definition know what the system does when the condition is false.

~~~xml
<decision-state id="hasItems">
    <if test="flowScope.cart.itemCount gt 0"
        then="reviewCart"
        else="emptyCart" />
</decision-state>
~~~

Suppose you only thought about a cart with items and omitted the empty case—the flow would lack an important business handling path. Depending on schema/version constraints, missing a required branch can cause a configuration error or result in no matching transition. Do not rely on an implicit "default" when designing a flow.

**The two target states must have distinct, meaningful roles.** For instance, pointing both `then` and `else` to `reviewCart` is usually a sign of a redundant condition. If both outcomes genuinely lead to the same step, remove the decision-state and transition directly to that step.

### 3.1. Do Not Arbitrarily Turn Invalid Data Into `else`

The following check is misleading if the model is not fully initialized:

~~~xml
<if test="flowScope.application.customer.age ge 18"
    then="adultReview"
    else="ageRestriction" />
~~~

If `application`, `customer`, or `age` has no value, the system may fail evaluation or fail to compare accurately. That is a **missing data** issue, not automatically a conclusion of "underage."

There are two common design approaches:

**Approach A — validate before deciding.** In `view-state`, bind the model and apply a validator to require a valid age field. When the `next` transition executes, the decision-state can trust that the model satisfies the verified preconditions.

~~~xml
<view-state id="enterDetails"
            view="application/enter-details"
            model="application">
    <transition on="next" to="checkAge"
                bind="true" validate="true" />
    <transition on="cancel" to="cancelled"
                bind="false" />
</view-state>
~~~

**Approach B — guard with an intentional condition.** If the model can arrive incomplete from multiple sources, check for null before accessing nested fields:

~~~xml
<decision-state id="hasAgeInformation">
    <if test="flowScope.application != null and
              flowScope.application.customer != null and
              flowScope.application.customer.age != null"
        then="checkAge"
        else="completePersonalInformation" />
</decision-state>
~~~

In SpEL, the `and` operator short-circuits, so each subsequent expression is evaluated only when the preceding conditions hold. The `else` branch here means **missing age data**, not **under 18 years old**. The two cases are separated into two decisions with different messages and handling paths.

## 4. Self-Contained Example: Selecting a Registration Flow by Account Type

Suppose the application has a registration input screen with the model `com.example.signup.RegistrationForm`. The form contains `accountType` (with values `PERSONAL` or `BUSINESS`) and `countryCode`. For business accounts, the system only accepts countries in a supported list.

Navigation requirements:

- Users choosing `PERSONAL` go to the personal account review screen.
- Users choosing `BUSINESS` have their country checked before going to the business review screen.
- Unsupported countries must lead to an explanation page that allows editing.
- Any account type other than `PERSONAL` or `BUSINESS` must be blocked by validation **or** handled as invalid data, rather than automatically treated as a business account.
- Users can go back or cancel; the flow ends only upon cancellation or successful registration submission.

### 4.1. Outcome Diagram

~~~mermaid
flowchart TD
    A["enterRegistration"] -->|"valid next"| B{"checkAccountType"}
    B -->|"PERSONAL"| C["reviewPersonal"]
    B -->|"not PERSONAL"| D{"checkBusinessType"}
    D -->|"BUSINESS"| E{"checkBusinessRegion"}
    D -->|"not BUSINESS"| X["invalidAccountType"]
    E -->|"supported"| F["reviewBusiness"]
    E -->|"unsupported"| G["unsupportedCountry"]
    C -->|"confirm"| H["persistRegistration"]
    F -->|"confirm"| H
    H -->|"success"| I(["completed"])
    H -->|"duplicate"| J["duplicateRegistration"]
    H -->|"failure"| K["saveError"]
    G -->|"edit"| A
    X -->|"edit"| A
    J -->|"edit"| A
    K -->|"back"| A
    A -->|"cancel"| L(["cancelled"])
~~~

Here, a false result from `checkAccountType` is not enough to assert that the user chose `BUSINESS`. Hence the `checkBusinessType` step is needed to avoid confusing an invalid value with another valid type.

### 4.2. XML Flow Definition

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <!-- Model shared across multiple steps of the flow. -->
    <var name="registration"
         class="com.example.signup.RegistrationForm" />

    <view-state id="enterRegistration"
                view="signup/enter-registration"
                model="registration">
        <transition on="next" to="checkAccountType"
                    bind="true" validate="true" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <decision-state id="checkAccountType">
        <if test="flowScope.registration.accountType == 'PERSONAL'"
            then="reviewPersonal"
            else="checkBusinessType" />
    </decision-state>

    <decision-state id="checkBusinessType">
        <if test="flowScope.registration.accountType == 'BUSINESS'"
            then="checkBusinessRegion"
            else="invalidAccountType" />
    </decision-state>

    <decision-state id="checkBusinessRegion">
        <if test="regionPolicyService.isSupported(
                      flowScope.registration.countryCode)"
            then="reviewBusiness"
            else="unsupportedCountry" />
    </decision-state>

    <view-state id="reviewPersonal"
                view="signup/review-personal">
        <transition on="back" to="enterRegistration" />
        <transition on="confirm" to="persistRegistration" />
    </view-state>

    <view-state id="reviewBusiness"
                view="signup/review-business">
        <transition on="back" to="enterRegistration" />
        <transition on="confirm" to="persistRegistration" />
    </view-state>

    <view-state id="invalidAccountType"
                view="signup/invalid-account-type">
        <transition on="edit" to="enterRegistration" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="unsupportedCountry"
                view="signup/unsupported-country">
        <transition on="edit" to="enterRegistration" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="persistRegistration">
        <evaluate expression="registrationService.save(
                                  flowScope.registration)" />
        <transition on="success" to="completed" />
        <transition on="duplicate" to="duplicateRegistration" />
        <transition on="failure" to="saveError" />
    </action-state>

    <view-state id="duplicateRegistration"
                view="signup/duplicate">
        <transition on="edit" to="enterRegistration" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="saveError" view="signup/save-error">
        <transition on="back" to="enterRegistration" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" view="signup/completed" />
    <end-state id="cancelled" />
</flow>
~~~

**Requirements for the example to run:** the project must provide the view templates, Java model, validator, `regionPolicyService`, and `registrationService`; the flow must be registered in `FlowDefinitionRegistry` alongside `FlowExecutor`, `FlowHandlerMapping`, and `FlowHandlerAdapter` when integrating with Spring MVC. The XML snippet describes navigation logic and does not declare those external beans itself.

For the transitions in `persistRegistration` to work as illustrated, `registrationService.save(...)` must return an outcome that SWF converts into event ID `success`, `duplicate`, or `failure` (for example, the corresponding strings). If the service throws an exception, there is **no** guarantee it becomes the `failure` event: errors must be handled via a separate mechanism or an action wrapper with a clear return-value contract.

### 4.3. Why Are Two decision-states Needed for Account Type?

A shorter single-step approach can create a semantic gap:

~~~xml
<!-- Anti-pattern: every value other than PERSONAL is treated as BUSINESS. -->
<decision-state id="checkAccountType">
    <if test="flowScope.registration.accountType == 'PERSONAL'"
        then="reviewPersonal"
        else="reviewBusiness" />
</decision-state>
~~~

If a request contains `accountType='UNKNOWN'` or `accountType=null`, the `else` branch will route to `reviewBusiness` even though the data is invalid. A validator accepting only the two values is still necessary, but the flow should have a clear contract in case data can arrive through a path other than the validated form.

In the complete example, the first `else` branch means "not PERSONAL"; the next decision-state checks precisely "whether it is BUSINESS." If that is also false, the user goes to `invalidAccountType` and can correct the information.

## 5. Two-State Outcomes vs. Multi-State Outcomes

### 5.1. When Is One `then/else` Pair Enough?

A Boolean pair fits when the rule is genuinely a yes/no question:

- Does the cart have at least one item?
- Has the user accepted the terms?
- Is the country code in the supported list?
- Does the current application have all required fields to move to the next step?

For these questions, `then` and `else` cover both valid outcomes. Still, input data must be checked to distinguish a **genuine false** from **missing/erroneous data**.

### 5.2. When Are More Than Two Branches Needed?

An application review workflow can return `APPROVED`, `REJECTED`, `PENDING`, and an invalid status. If you only check `status == 'APPROVED'` and send everything else to `REJECTED`, the flow loses the meaning of `PENDING`.

You can chain decision-states to distinguish each value:

~~~xml
<decision-state id="isApproved">
    <if test="flowScope.application.status == 'APPROVED'"
        then="approvedView"
        else="isRejected" />
</decision-state>

<decision-state id="isRejected">
    <if test="flowScope.application.status == 'REJECTED'"
        then="rejectedView"
        else="isPending" />
</decision-state>

<decision-state id="isPending">
    <if test="flowScope.application.status == 'PENDING'"
        then="pendingView"
        else="unexpectedStatus" />
</decision-state>
~~~

Three checks produce four clearly described paths: approved, rejected, pending, and invalid. If there are many complex statuses or a service must perform calculations, consider an `action-state` that produces the corresponding **outcome events** and uses explicit `<transition on="...">` elements.

Example handling an action's outcomes:

~~~xml
<action-state id="evaluateApplication">
    <evaluate expression="applicationEvaluator.evaluate(
                              flowScope.application)" />
    <transition on="approved" to="approvedView" />
    <transition on="rejected" to="rejectedView" />
    <transition on="pending" to="pendingView" />
    <transition on="error" to="evaluationError" />
</action-state>
~~~

In this case, `applicationEvaluator.evaluate(...)` must **actively return an outcome** with an agreed event ID; `error` is not an event automatically generated for every exception. If the service returns a result object instead of a string/outcome, you must convert that result into an appropriate event or store the data and pass through a decision-state.

### 5.3. Every State Must Have a Reasonable Recovery or Termination Path

Outcome coverage does not stop at declaring all `then`/`else` branches. After branching, the user needs to know what to do next. You can design:

| Outcome Type | Typical Target State | Termination Condition |
|---|---|---|
| Eligible | Review view, then data-writing action | Reaches `end-state` only after saving succeeds |
| Missing information | View requesting additional info | Return to form and retry |
| Does not meet business rules | Explanation view or end-state | Depends on editability and product rules |
| User cancels | `end-state` `cancelled` | Actively ends the flow |
| Undetermined outcome | Waiting view / temporary notice | Do not automatically equate with rejection |
| System error | Recovery view or error handling | Preserve appropriate state, avoid losing entered data |

Use `end-state` only when you genuinely want to terminate the execution. For a subflow, the `end-state` ID is also the outcome sent back to the parent flow, so give it a meaningful name such as `verified`, `cancelled`, or `rejected`.

## 6. Common Mistakes with `then` and `else`

### 6.1. Confusing Boolean Results with Event IDs

In a `decision-state`:

~~~xml
<if test="flowScope.cart.totalAmount ge 100000"
    then="reviewOrder"
    else="belowMinimum" />
~~~

`then`/`else` depend on the **Boolean value of `test`**. There is no `true` or `false` event ID that the user submits to pick a branch. Conversely, in `view-state` and `action-state`, `transition on="next"` or `on="success"` reacts to an emitted **event ID**.

Read the sequence accurately: the `next` button leaves the input screen → SWF enters the decision-state → checks the Boolean → automatically goes to the target state.

### 6.2. Using `else` to Mask Service Errors

The snippet `test="riskService.isSafe(flowScope.order)"` will follow the `else` branch if the service returns `false`. If the service throws an exception due to a timeout or connection error, you should not treat the order as failing the check. Define proper error handling, log the cause, and avoid writing data based on an uncertain outcome.

### 6.3. Conditions with Side Effects

Avoid placing a call like `orderService.placeOrder(...)` inside `test`. A decision-state is for making a decision; order-writing operations belong in an action/service with transactions and duplicate checks. When a user refreshes or resubmits a request, avoid a design where a Boolean check accidentally creates the order a second time.

### 6.4. Infinite Self-Looping

~~~xml
<!-- Anti-pattern: no view or event to modify the data. -->
<decision-state id="waitForApproval">
    <if test="flowScope.application.approved"
        then="reviewApplication"
        else="waitForApproval" />
</decision-state>
~~~

If the condition does not change, SWF keeps returning to the decision state without waiting for the user. Replace the `else` branch with a screen showing a pending status, let the flow end safely, or delegate re-checking to an appropriate request/task.

### 6.5. Trusting Client-Side Data

Forms can be tampered with to send arbitrary `accountType`, `approved`, or `isAdmin` values. Validation determines whether data is valid for use in the flow; authorization, payment confirmation, or account creation operations must still be checked by the service against trusted server-side data.

### 6.6. Ignoring Data Changing Over Time

A `then` branch indicates the check was true **at the moment of entering the decision-state**. Balance, inventory, access permissions, or order status can change before the user confirms. The service layer executing the business operation must re-verify critical preconditions at write time.

## 7. Testing Outcome Coverage

A solid test suite must traverse both `then` and `else` branches, boundary cases, and error branches. For the sample registration flow in section 4:

| Test Case | Input / Condition | Expected State |
|---|---|---|
| Personal account | `accountType='PERSONAL'`, valid form | `reviewPersonal` |
| Supported business | `BUSINESS` and `regionPolicyService.isSupported(...) == true` | `reviewBusiness` |
| Out-of-region business | `BUSINESS` and service returns `false` | `unsupportedCountry` |
| Invalid account type | `accountType='UNKNOWN'`, via a data path not blocked earlier | `invalidAccountType` |
| Form missing required field | `accountType=null`, validator reports error | Stays on `enterRegistration`, does not enter decision-state |
| User cancels | `cancel` event on the input form | `cancelled` |
| Service saves successfully | `success` event from `persistRegistration` | `completed` |
| Duplicate registration | `duplicate` outcome | `duplicateRegistration` |
| Normalized business failure | `failure` outcome | `saveError` |
| Service throws exception | Exception not converted to an outcome | Follows configured exception handling mechanism |

The `UNKNOWN` and `null` test examples follow different paths because a form request may already be blocked by validation before reaching the decision-states. You cannot claim a test covers `invalidAccountType` if it always uses data blocked by the validator at the input step. You can start the flow at the appropriate state using SWF's testing utilities or test the branching unit directly with a prepared state.

### 7.1. Boundary Testing

If the rule is `age ge 18`, use at least three values:

- `17`: condition false → `else`.
- `18`: condition true right at the boundary → `then`.
- `19`: condition true past the boundary → `then`.

For `totalAmount ge 100000`, test `99999`, `100000`, and `100001`. These tests help catch mixing up `gt` (greater than) with `ge` (greater than or equal).

### 7.2. Tracing Each Branch Across the Entire Flow

For each `decision-state`, answer these questions:

1. Which test data makes `test` return `true`?
2. Which test data makes `test` return `false`?
3. Does each outcome reach the right state ID?
4. From the target state, can the user continue, edit, cancel, or finish as required?
5. How are missing/null values, wrong data types, or exceptions controlled?
6. Can the user go back and re-enter data without losing required information in `flowScope`?
7. If the final operation is submitted twice, does the business layer prevent duplicate writes when needed?

You can use Spring Web Flow's XML flow testing support or Spring MVC integration tests to send events and observe the current state. Tests that only assert HTTP status 200 are not enough: verify the **state after the transition**, validation errors, and data in scope.

### 7.3. Tracing Branches During Diagnosis

When a flow takes the wrong path:

1. Confirm that the event in the preceding `view-state` is correct and binding/validation passed.
2. Confirm that the flow actually entered the decision-state under inspection.
3. Inspect the actual data used by the `test` expression, avoiding logging sensitive details.
4. Distinguish an expression returning `false` from an exception during evaluation.
5. Check whether the state IDs in `then` and `else` exist and render/execute properly.
6. Check the ordering of chained decision-states to avoid accidentally lumping undetermined states into `else`.

## 8. Hands-on Exercise

Design a service registration flow with three application types: `PERSONAL`, `BUSINESS`, and `NON_PROFIT`. The rule is that personal applications can be reviewed immediately, business applications must verify the country, and non-profit applications must verify supporting documents.

Requirements:

1. Create a `view-state` for entering the application with form binding and validation.
2. Use chained `decision-state` elements with `<if test="..." then="..." else="..."/>` to distinguish **the exact three valid types**, while routing invalid types to an explanation view.
3. For business applications, check a Boolean from a service; distinguish an unsupported country from a service error.
4. For non-profit applications, if documents are missing, route back to the upload/supplement step; if complete, go to review.
5. Create a saving step using `action-state`, distinguishing `success`, `duplicate`, and `failure` outcomes, reaching `end-state` `completed` only when saving genuinely succeeds.
6. Write a test table covering `then` and `else` for **every decision-state**, one null case, one boundary case, and one service exception.

The exercise is complete when, by looking at the flow definition and test table, you can determine **how every outcome is handled**, which cases proceed, which cases go back, which cases require recovery, and when the flow ends. `then` and `else` are two clear navigation gates; true quality lies in ensuring all business outcomes have the right path and are thoroughly tested.
