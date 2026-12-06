# Multiple `end-state`s for Completion, Rejection, and Cancellation

## 1. A Flow Can Terminate with Multiple Business Outcomes

In **Spring Web Flow**, a journey such as service registration, application review, or order placement often has multiple paths. A user may submit valid information and complete the process, fail to meet business rules and get rejected, or actively cancel before confirming. These paths can share many **states**, yet terminate with different outcomes.

Example of a review workflow:

- **Completed:** the application is eligible; the system records it and issues a reference code.
- **Rejected:** the application is evaluated but does not meet requirements; the system saves the rejection reason.
- **Cancelled:** the user actively stops the process before submitting the application.

Spring Web Flow represents final outcomes using multiple **`<end-state>`** elements within the same flow. Each end-state has its own `id`; when execution enters an end-state, the flow ends and that ID becomes the flow's **outcome**.

```mermaid
stateDiagram-v2
    [*] --> review
    review --> evaluate: submit
    review --> cancelled: cancel
    evaluate --> complete: eligible
    evaluate --> rejected: ineligible
    complete --> [*]
    rejected --> [*]
    cancelled --> [*]
```

The key point is that **completion, rejection, and cancellation are three distinct business outcomes**. They may require different messages, auditing, navigation, and follow-up handling. If every path ends in a single generic end-state, callers have a hard time knowing how the flow actually ended.

## 2. How Do `end-state` and Outcome Relate?

`<end-state>` is a state that terminates a flow session. When the flow enters an end-state:

1. The current flow session ends.
2. The ID of the end-state is used as the **outcome ID**.
3. Outputs declared in the end-state are placed into the outcome output map.
4. If this is a root flow, the entire flow execution ends and external infrastructure handles the final response.
5. If this is a subflow, the parent flow resumes at `<subflow-state>` and receives the outcome ID as an event to select a transition.

| Concept | Example | Role |
| --- | --- | --- |
| Flow ID | `applicationReview` | Identifies the flow definition in the registry |
| State ID | `review`, `evaluate`, `complete` | Identifies a state inside the flow |
| Event ID | `submit`, `cancel` | Event triggering a transition in the current state |
| End-state ID | `completed`, `rejected`, `cancelled` | Identifies the outcome when the flow ends |
| Outcome ID | `completed` | ID returned when the flow ends; defaults to the end-state ID |
| Output attribute | `reference`, `reasonCode` | Data returned alongside a specific outcome |

**The end-state ID is the outcome ID by default.** Example:

```xml
<end-state id="completed"/>
<end-state id="rejected"/>
<end-state id="cancelled"/>
```

When the flow ends at `rejected`, the caller receives outcome `rejected`; when it ends at `cancelled`, the caller receives outcome `cancelled`. The outcome is neither the name of the event just submitted nor the state prior to termination.

### 2.1. Root Flows and Subflows Handle Outcomes Differently

| Context | After Entering `end-state` |
| --- | --- |
| Root flow | Flow execution ends; final response is chosen per end-state configuration and Spring MVC/`FlowHandler` integration |
| Subflow | Subflow session ends; parent flow resumes at `subflow-state` and uses the outcome ID to select a transition |

An `end-state` can declare `view` to select a final view when it ends a root flow. When ending a subflow, further navigation responsibility belongs to the parent flow; the end-state's ID becomes the result the parent handles. Do not assume a subflow's end-state will render a standalone page like a root flow does.

## 3. Designing the Three Outcomes: `completed`, `rejected`, and `cancelled`

Before writing XML, define the meaning of each outcome:

| Outcome | Entry Condition | Data to Return | Typical Actions |
| --- | --- | --- | --- |
| `completed` | Business process succeeded | Reference code, record ID, confirmation timestamp | Display confirmation, send notification after commit |
| `rejected` | Evaluated and determined ineligible | Reason code, disclosable guidance info | Display rejection result, save audit |
| `cancelled` | User actively cancelled or took a defined cancel branch | May need no output; sometimes a cancellation source code | Return to list, release draft data |

Standardize ID naming by module convention. Use business-meaningful words such as `completed`, `rejected`, `cancelled`; avoid vague IDs like `end1`, `done2`, or `finish`.

### Rejection Is Not the Same as a Validation Error

- **Validation error:** the user omits a field or enters an invalid format, e.g., an invalid email. Typically the flow keeps the user on the `view-state` to fix it; this is not a final rejection outcome.
- **Business rejection:** data is complete enough to evaluate, yet business rules conclude the application is ineligible. This can be the `rejected` outcome.
- **Technical failure:** database connection loss, service timeout, or programming bug. This is an exception/failure to handle per error policy; do not automatically turn it into `rejected`.
- **Cancellation:** the user actively stops the process. This is a navigation choice, not a validation error or exception.

Do not use end-state `rejected` as a substitute for Web Flow's message context. If the user simply needs to fix a field, keep the flow on the `view-state` and show the error right on the form.

## 4. XML Flow Example with Three `end-state`s

Suppose the `applicationReview` flow reviews an application. The user reviews details in state `review`, then sends event `submit` or `cancel`. The system evaluates eligibility; if eligible, it completes; if not, it rejects.

**`/WEB-INF/flows/application/application-review-flow.xml`:**

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <input name="applicationId" type="long" required="true"/>
    <var name="application"
         class="com.example.application.ApplicationDraft"/>

    <on-start>
        <evaluate expression="applicationService.loadForReview(applicationId)"
                  result="flowScope.application"/>
    </on-start>

    <view-state id="review"
                view="application/review"
                model="application">
        <transition on="submit" to="evaluateEligibility"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <decision-state id="evaluateEligibility">
        <if test="flowScope.application.eligible"
            then="completeApplication"
            else="recordRejection"/>
    </decision-state>

    <action-state id="completeApplication">
        <evaluate expression="applicationService.complete(flowScope.application)"
                  result="flowScope.reference"/>
        <transition on="success" to="completed"/>
    </action-state>

    <action-state id="recordRejection">
        <evaluate expression="applicationService.recordRejection(flowScope.application)"
                  result="flowScope.reasonCode"/>
        <transition on="success" to="rejected"/>
    </action-state>

    <end-state id="completed">
        <output name="reference" value="flowScope.reference"/>
    </end-state>
    <end-state id="rejected">
        <output name="reasonCode" value="flowScope.reasonCode"/>
    </end-state>
    <end-state id="cancelled"/>
</flow>
```

The example illustrates different responsibilities:

1. `review` is a `view-state` displaying data for the user to review.
2. Event `submit` transitions to `evaluateEligibility`.
3. `decision-state` picks the next state based on the evaluation result.
4. `completeApplication` performs completion business logic; only when the action returns event `success` does the flow proceed to `completed`.
5. `recordRejection` records the rejection decision and reason code, then moves to `rejected`.
6. Event `cancel` goes straight to `cancelled`; `bind="false"` and `validate="false"` prevent binding/validating form data upon cancellation.

`ApplicationDraft`, `applicationService`, and the methods in the example are application-defined components. `eligible` must be computed from server-side business rules; never trust a browser-submitted hidden field or parameter to decide whether an application is approved.

### 4.1. Outputs Declared Only on Their Corresponding `end-state`

End-state `completed` returns `reference`; end-state `rejected` returns `reasonCode`; end-state `cancelled` returns no data. Callers must not assume every outcome carries both attributes.

You can declare an output without writing an expression if a variable of the same name already exists in flow scope:

```xml
<end-state id="completed">
    <output name="reference"/>
</end-state>
```

In this case, Web Flow reads `reference` from flow scope. If you want to specify a source or rename it, use the `value` attribute:

```xml
<end-state id="rejected">
    <output name="reasonCode" value="flowScope.rejection.code"/>
</end-state>
```

Outputs are **intentional return values**. Do not export the entire flow scope to callers; return only the attributes needed for the parent flow or integration layer to continue processing.

## 5. Navigating from States to the Right `end-state`

### 5.1. User Actively Cancels

```xml
<view-state id="review" view="application/review">
    <transition on="cancel" to="cancelled"
                bind="false" validate="false"/>
</view-state>
<end-state id="cancelled"/>
```

A cancel button in the view emits the `cancel` event:

```html
<button type="submit" name="_eventId_cancel">Cancel application</button>
```

The view must submit the form to the current execution's `flowExecutionUrl`. Event name `_eventId_cancel` matches `on="cancel"`; `to="cancelled"` points to the end-state ID. A cancel button alone does not prove the flow was cancelled: only once the transition is processed and execution actually enters end-state `cancelled` is the outcome `cancelled`.

### 5.2. Business Rejection Decision

```xml
<decision-state id="checkEligibility">
    <if test="eligibilityService.isEligible(flowScope.application)"
        then="complete" else="reject"/>
</decision-state>

<action-state id="reject">
    <evaluate expression="applicationService.recordRejection(flowScope.application)"
              result="flowScope.reasonCode"/>
    <transition on="success" to="rejected"/>
</action-state>

<end-state id="rejected">
    <output name="reasonCode" value="flowScope.reasonCode"/>
</end-state>
```

`decision-state` only selects the branch. Recording the rejection reason lives inside `action-state`, allowing separate transactions, auditing, and testing. If recording the rejection fails due to a database error, the flow should not pretend it ended with outcome `rejected`.

### 5.3. Completing After an Action Succeeds

```xml
<action-state id="complete">
    <evaluate expression="applicationService.complete(flowScope.application)"
              result="flowScope.reference"/>
    <transition on="success" to="completed"/>
</action-state>

<end-state id="completed">
    <output name="reference" value="flowScope.reference"/>
</end-state>
```

Enter `completed` only after the action succeeds. If the service needs to return distinct business events, define matching transitions and thoroughly test the return contract. Do not send emails or invoke external systems as if the transaction succeeded before the database transaction successfully commits.

## 6. Root Flow: Handling Outcomes After Execution Ends

When a root flow ends, Spring Web Flow produces an outcome containing the end-state ID and output map. The Spring MVC integration layer can use the outcome to select a response or redirect.

A custom handler can distinguish the three outcomes:

```java
package com.example.application.web;

import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.nio.charset.StandardCharsets;
import org.springframework.webflow.execution.FlowExecutionOutcome;
import org.springframework.webflow.mvc.servlet.AbstractFlowHandler;
import org.springframework.web.util.UriUtils;

public class ApplicationReviewFlowHandler extends AbstractFlowHandler {

    @Override
    public String getFlowId() {
        return "applicationReview";
    }

    @Override
    public String handleExecutionOutcome(
            FlowExecutionOutcome outcome,
            HttpServletRequest request,
            HttpServletResponse response) {

        if ("completed".equals(outcome.getId())) {
            String reference = outcome.getOutput().getString("reference");
            String encoded = UriUtils.encodePathSegment(
                    reference, StandardCharsets.UTF_8);
            return "contextRelative:/applications/completed/" + encoded;
        }
        if ("rejected".equals(outcome.getId())) {
            String reasonCode = outcome.getOutput().getString("reasonCode");
            String encoded = UriUtils.encodeQueryParam(
                    reasonCode, StandardCharsets.UTF_8);
            return "contextRelative:/applications/rejected?reason=" + encoded;
        }
        if ("cancelled".equals(outcome.getId())) {
            return "contextRelative:/applications";
        }
        return null;
    }
}
```

Register the handler under a bean name matching the flow ID:

```java
@Bean(name = "applicationReview")
public ApplicationReviewFlowHandler applicationReviewFlowHandler() {
    return new ApplicationReviewFlowHandler();
}
```

This is an optional integration piece; a root flow can still use end-state view selection or the application's default policy. When using dynamic redirects, validate and encode outputs before building URLs; never use untrusted data to construct arbitrary redirects. Target controllers must verify data access permissions based on the current principal, not merely on the user knowing the reference.

**Note:** `handleExecutionOutcome(...)` runs only at the root flow outcome boundary per MVC configuration. If the flow is a subflow, `end-state` returns the outcome to the parent; the parent handles the result in a `subflow-state` transition.

## 7. Subflows Returning Multiple Outcomes to a Parent Flow

Multiple end-states are especially useful when a flow is reused as a subflow. For instance, a parent flow `onboarding` invokes subflow `applicationReview`. The subflow can complete, reject, or cancel; the parent chooses a different transition for each outcome.

### 7.1. Child Flow Declares `end-state`s and Outputs

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="application"/>

    <view-state id="review" view="application/review" model="application">
        <transition on="submit" to="evaluate"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <decision-state id="evaluate">
        <if test="application.eligible"
            then="completed" else="rejected"/>
    </decision-state>

    <end-state id="completed">
        <output name="reference" value="application.reference"/>
    </end-state>
    <end-state id="rejected">
        <output name="reasonCode" value="application.rejectionCode"/>
    </end-state>
    <end-state id="cancelled"/>
</flow>
```

This is an illustrative child flow excerpt; in a real application, decisions and status updates must pass through server-side services rather than merely reading properties editable via form binding.

### 7.2. Parent Flow Receives Each Outcome

```xml
<subflow-state id="reviewApplication" subflow="applicationReview">
    <input name="application" value="flowScope.application"/>

    <transition on="completed" to="applicationCompleted">
        <evaluate expression="flowScope.reference = currentEvent.attributes.reference"/>
    </transition>
    <transition on="rejected" to="applicationRejected">
        <evaluate expression="flowScope.reasonCode = currentEvent.attributes.reasonCode"/>
    </transition>
    <transition on="cancelled" to="applicationCancelled"/>
</subflow-state>

<view-state id="applicationCompleted" view="onboarding/completed"/>
<view-state id="applicationRejected" view="onboarding/rejected"/>
<view-state id="applicationCancelled" view="onboarding/cancelled"/>
```

When the subflow ends at `completed`, the parent receives event `completed` along with output `reference` in `currentEvent.attributes`. Similarly, outcome `rejected` returns `reasonCode`; outcome `cancelled` has no required output.

Do not declare just one generic transition if the parent needs to react differently to each result. Separating outcomes clarifies the contract between parent and child flows and enables testing each branch independently.

### 7.3. Distinguishing Subflow Outputs from Shared Scope Data

| Exchange Mechanism | When Appropriate | Notes |
| --- | --- | --- |
| Subflow input | Parent passes required data when invoking subflow | Pass only what the child needs; do not pass entire flow scope |
| End-state output | Subflow returns results tied to a specific outcome | Parent reads via `currentEvent.attributes` in the matching transition |
| Conversation scope | Parent and child genuinely need to share conversation-level data | Must control ownership and mutations |
| Database / service | Data must persist or live beyond the flow lifecycle | Requires explicit transactions and authorization |

An output map is the clearest contract when a child flow needs to report results back to its parent. Avoid using conversation scope as an implicit data channel that couples callers to internal subflow details.

## 8. Handling Transactions and Side Effects by Outcome

The three outcomes do not guarantee transactions on their own. They only describe how the flow terminated; database writes are still governed by services/transaction managers.

| Branch | Action Before `end-state` | What to Ensure |
| --- | --- | --- |
| `completed` | Record application/order and generate reference | Return outcome only after write succeeds |
| `rejected` | Save decision and reason code | Audit the reason; do not record completed status |
| `cancelled` | Close draft or release reservation if needed | Cancellation is idempotent; do not delete out-of-scope committed data |

If using flow-managed persistence, only an `end-state` configured with commit performs the final commit via listener mechanisms. If using service-managed transactions, the service defines transaction boundaries. Never confuse entering an `end-state` with the database automatically committing all changes.

Some side effects—such as sending emails, publishing messages, or calling payment gateways—cannot be rolled back. Perform them after commit or use an outbox/idempotency pattern appropriately. If a user double-clicks Confirm, the service must use an idempotency key or mechanism to prevent creating two applications/orders.

### Cancellation Does Not Roll Everything Back

If before the user clicked Cancel, the application already committed a reservation or sent an external notification, end-state `cancelled` does not automatically undo those actions. You need an explicit cancellation/compensation action, such as releasing the reservation, and tests for when compensation fails.

## 9. Designing Rejection Reason Codes and Messages

End-state `rejected` can return a reason code:

```xml
<end-state id="rejected">
    <output name="reasonCode" value="flowScope.reasonCode"/>
</end-state>
```

Use stable codes such as:

| Reason Code | Internal Meaning | Displayable Message |
| --- | --- | --- |
| `INELIGIBLE` | Does not meet program criteria | Application does not currently meet eligibility criteria |
| `LIMIT_EXCEEDED` | Exceeds business threshold | Request exceeds the permitted limit |
| `DOCUMENT_REQUIRED` | Missing mandatory documents after evaluation | Application requires supporting documents per guidelines |

Never return stack traces, SQL queries, security details, or granular fraud-detection rules to the client. You can write internal details to a controlled audit log while keeping outputs limited to approved public codes.

If a rejection reason contains sensitive data, return only a generic code to the parent flow/controller. The target controller must still check authorization before displaying detailed information.

## 10. Testing Each `end-state`

A flow with three outcomes requires at least three termination scenarios. Do not test only the happy path and assume the other branches work.

| Test Case | Condition / Operation | Expectation |
| --- | --- | --- |
| Completed | Eligible application, `submit` event, complete action succeeds | Execution ends, outcome `completed`, has output `reference` |
| Rejected | Ineligible application | Outcome `rejected`, has `reasonCode`, no completion reference |
| Cancelled | User sends `cancel` event on review state | Outcome `cancelled`, completion action does not run |
| Validation error | Form missing data or malformed | Stays on `view-state` for editing; does not enter `rejected` |
| Action fails | Complete service throws exception | Does not return fake `completed` outcome |
| Missing output | Enters `end-state` but output variable does not exist | Test catches null/missing output before caller uses it |
| Subflow completed | Subflow returns `completed` | Parent selects `completed` transition and receives output |
| Subflow rejected | Subflow returns `rejected` | Parent follows rejection branch, not confused with exception |
| Subflow cancelled | Subflow returns `cancelled` | Parent handles defined cancellation branch |
| Double submit | Two confirm requests for the same application | Service does not create two business records |

### Test Example with `AbstractXmlFlowExecutionTests`

Spring Web Flow provides test support to run XML flows without a browser. The example below uses the JUnit 3 style of `AbstractXmlFlowExecutionTests`; the test flow takes input `eligible` to exercise both decision branches.

**`outcome-test-flow.xml` in test resources:**

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="eligible" type="boolean" required="true"/>

    <view-state id="review" view="application/review">
        <transition on="submit" to="evaluate"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <decision-state id="evaluate">
        <if test="flowScope.eligible"
            then="completed" else="rejected"/>
    </decision-state>

    <end-state id="completed"/>
    <end-state id="rejected"/>
    <end-state id="cancelled"/>
</flow>
```

```java
package com.example.application;

import org.springframework.binding.collection.LocalAttributeMap;
import org.springframework.binding.collection.MutableAttributeMap;
import org.springframework.webflow.config.FlowDefinitionResource;
import org.springframework.webflow.config.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class ApplicationReviewFlowTests
        extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory factory) {
        return factory.createClassPathResource(
                "outcome-test-flow.xml", getClass());
    }

    private void startWithEligibility(boolean eligible) {
        MutableAttributeMap<Object> input = new LocalAttributeMap<>();
        input.put("eligible", eligible);
        startFlow(input, new MockExternalContext());
    }

    public void testEligibleApplicationCompletes() {
        startWithEligibility(true);
        assertCurrentStateEquals("review");

        MockExternalContext request = new MockExternalContext();
        request.setEventId("submit");
        resumeFlow(request);

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("completed");
    }

    public void testIneligibleApplicationIsRejected() {
        startWithEligibility(false);
        MockExternalContext request = new MockExternalContext();
        request.setEventId("submit");
        resumeFlow(request);

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("rejected");
    }

    public void testUserCanCancel() {
        startWithEligibility(true);
        MockExternalContext request = new MockExternalContext();
        request.setEventId("cancel");
        resumeFlow(request);

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("cancelled");
    }
}
```

The test fixture declares input `eligible`; `startFlow(input, ...)` supplies the value to the flow and `decision-state` reads it from flow scope. This fixture isolates branching behavior to test all three outcomes; the production flow in section 4 still obtains its decision from a server-side service. To verify outputs, add tests for the flow result/parent transition or inspect outcomes at the adapter appropriate for your version's test harness.

In a real application, never let the client decide `eligible`. The test input simply simulates both branches; production must retrieve the result from a trusted service.

## 11. Common Mistakes

| Symptom | Cause | Fix |
| --- | --- | --- |
| Flow always returns `completed` | Decision expression always true or transition points straight to success end-state | Check the condition and test the false branch too |
| Clicking Cancel still saves the application | Write action ran before the cancel branch or wrong cancel transition | Place write action after decision/confirm; check transactions and side effects |
| Subflow outcome does not match parent | Parent transition `on` does not match child end-state ID | Cross-check outcome ID and transition event |
| Parent cannot read output | End-state omits `<output>` or wrong name | Declare `<output>` and read exact `currentEvent.attributes.*` |
| Caller thinks validation error means `rejected` | Mixing input errors with business decisions | Keep form on `view-state` for validation; reserve `rejected` for final decisions |
| Outcome is `completed` but missing `reference` | Service didn't return ID or wrong output expression | Check `flowScope` and output mapping |
| Exception turns into `cancelled` | Overly broad catch routing all errors to cancel end-state | Distinguish intentional cancellation from exceptions |
| Event sent after flow ended | Client uses an old execution URL | Display final result and handle nonexistent execution |
| Two records created after double-click | Completion action is not idempotent | Use idempotency key/unique constraint and transaction |
| Subflow cancellation ends parent too | Parent maps `cancelled` outcome to an end-state instead of a resume state | Declare separate transitions and decide policy in parent |

When debugging, inspect in order: **event → transition → state/action → end-state → outcome ID → output map → caller**. If the flow is a subflow, add checking the transition in the parent.

## 12. Hands-on Exercise

Design a `loanApplication` flow with these outcomes:

1. `approved`: loan approved, returns `loanReference`.
2. `rejected`: application fails policy, returns `reasonCode`.
3. `cancelled`: user cancels before confirming.

Requirements:

- Create an input state and a review state.
- Use `decision-state` or `action-state` to call a server-side evaluation service.
- Run the loan-creation action only after eligibility is accepted.
- Create three end-states with distinct IDs and declare outputs only on branches that need to return data.
- Call this flow from a parent `customerOnboarding` flow; the parent handles the three outcomes with three separate transitions.
- Write tests for completion, rejection, cancellation, validation errors, and service errors.
- Test double submission and verify cancellation leaves no unintended side effects.

**Completion criteria:** the learner can explain why a flow has multiple end-states, how an end-state ID becomes an outcome, why outputs are returned only per matching outcome, and how a parent flow reacts differently to each outcome.

## 13. Key Takeaways

- A flow can have **multiple `<end-state>` elements**, each representing a distinct final outcome.
- **The ID of an `end-state` is the outcome ID** returned when the flow terminates.
- `completed`, `rejected`, and `cancelled` should have clear business meanings and never be used interchangeably.
- Validation errors typically keep the user on a `view-state`; rejection is a final business decision; technical failures must be handled as exceptions.
- `<output>` declares data returned alongside an outcome; callers must not assume every outcome carries the same outputs.
- A root flow terminates the entire execution; a subflow terminates and returns an outcome for the parent to pick a transition.
- `end-state` does not guarantee transaction commit or rollback by itself; actions/services must manage side effects and idempotency.
- Test every outcome, output, subflow branch, and error case to avoid flows always falling into the success branch.

### References

- [Spring Web Flow 3.0 Reference Guide – Defining Flows](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/): states, transitions, `end-state`, and outcomes.
- [Spring Web Flow 3.0 Reference Guide – Calling Sub-flows](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#calling-sub-flows): end-state IDs returned to parent as outcome events and how to read outputs.
- [Spring Web Flow 3.0 Reference Guide – Flow Input and Output](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#flow-input-and-output): declaring inputs/outputs and per-end-state outputs.
- [EndState Javadoc](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/EndState.html): root flow and subflow lifecycle upon entering an end-state.
- [SubflowState Javadoc](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/SubflowState.html): invoking subflows, input/output mapping, and outcome-based transitions.
