# Organizing Test Paths for Success, Error, Back, and Cancel

A flow can handle the enter-and-confirm happy path properly yet still lose data when the user goes back or accidentally submit an order when the user clicks cancel. Flow testing therefore needs to reflect realistic user choices and different service outcomes.

In the **Flow Testing** chapter of the `SPRING_WEB_FLOW` module, this lesson focuses on organizing execution paths into a readable, maintainable test suite. The goal is to protect contracts across states, events, transitions, scoped data, and side effects, while clarifying which parts require separate testing for form binding, validation, Spring MVC integration, or session recovery.

## 1. A Test Path Is a Scenario with a Contract

A test path describes a starting point, preconditions, an event sequence, and observable outcomes. It is not a filesystem path to an XML file or test directory.

Example:

```text
Start:    new flow, draft present
Event:    next → confirm
Service:  validation passes; order submitted successfully
Result:   outcome done, output has reference code, submitted exactly once
```

For a backward branch:

```text
Start:    review, entered draft present
Event:    back
Result:   returns to edit, data preserved, order not submitted
```

Checking only the final state is rarely enough. Two different paths might both end up at `edit` yet carry different meanings: invalid data, service rejection, or intentional user backtracking. Each case requires assertions on appropriate data and side effects.

A test contract should answer four questions:

1. Which event did the user or service generate?
2. Which state is the flow in, or with which outcome did it end?
3. Does data needed to continue remain accurate?
4. Which business operations must have executed, or strictly must not have executed?

## 2. Draw the Graph Before Choosing Tests

Suppose an order flow has this structure:

```mermaid
stateDiagram-v2
    [*] --> edit
    edit --> validate: next
    edit --> cancelled: cancel
    validate --> review: valid
    validate --> edit: invalid
    review --> submit: confirm
    review --> edit: back
    review --> cancelled: cancel
    submit --> done: success
    submit --> edit: rejected
    submit --> recovery: unavailable
    recovery --> edit: back
    recovery --> cancelled: cancel
    done --> [*]
    cancelled --> [*]
```

Here, events originate from two sources:

- The user generates `next`, `confirm`, `back`, and `cancel` on interactive screens.
- Actions return `valid`, `invalid`, `success`, `rejected`, and `unavailable` for the engine to choose the next transition.

Never fire `success` directly at `review` to test completion. The real journey requires `confirm`, and then the `submit` action produces `success`. Tests must traverse the orchestration they are responsible for protecting.

### Distinguishing Error Categories

| Error type | Detection point | What to verify |
| --- | --- | --- |
| Binding | Converting request parameters to model | Rejected values redisplayed; business operations not invoked |
| Validation | Checking input data or preconditions before next step | Stay on or return to form with appropriate feedback |
| Business rejection | Service accepts request and decides not to approve | Return to editable state, do not report success |
| Classified failure | Action layer knows service did not accept request | Route to recovery state per contract |
| Uncertain outcome | Timeout where request might have been accepted | Retain tracking reference, check status before retrying |
| Unexpected exception | Coding or infrastructure bug outside handled cases | Test actual exception-handling mechanism, do not assume auto-recovery |

The example chooses `unavailable` with a narrow contract: the service guarantees it did not accept the request and created no order. If a system lacks this guarantee, the recovery path must switch to status checking rather than arbitrarily letting users edit and resubmit.

## 3. Building a Path Matrix and Pass Criteria

A matrix separates choosing test cases from writing fixture code.

| ID | Starting point | Event or controlled result | Expected destination | Additional assertions |
| --- | --- | --- | --- | --- |
| P01 | New flow | `next`, valid, `confirm`, success | `done` | Output present; submitted once |
| P02 | `edit` | `next`, invalid | `edit` | Error code present; draft kept; not submitted |
| P03 | `review` | `confirm`, rejected | `edit` | Business error code; no success outcome |
| P04 | `review` | `confirm`, unavailable | `recovery` | Draft kept; no automatic retry |
| P05 | `review` | `back` | `edit` | Data intact; not submitted |
| P06 | `edit` | `cancel` | `cancelled` | Ended; not submitted |
| P07 | `review` | `cancel` | `cancelled` | Ended; not submitted |
| P08 | `recovery` | `cancel` | `cancelled` | Ended; no additional submission |
| P09 | `recovery` | `back` | `edit` | Draft kept and editable |
| P10 | New flow | invalid → edit → valid → success | `done` | Old error cleared; new data used |
| P11 | New flow | review → back → edit → review → success | `done` | Submits edited content, not stale review data |

P01 tests an end-to-end journey from start to finish. P02–P09 can be branch tests with explicit starting states and fixtures. P10–P11 test short histories where results depend on prior errors or backward edits.

There is no need to enumerate infinite `back → next → back → next` loops. Pick a finite number of cycles sufficient to expose specific risks such as stale data, uncleared errors, or duplicate action calls. If a specific iteration count has business significance, add a case at that boundary.

## 4. Sample Flow Definition to Cross-Reference with Tests

The XML below illustrates the orchestration contract in the matrix. Views do not yet declare models/binders; data validation is simulated through actions to focus on paths. This is not a complete production form-binding configuration.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="orderActions.newDraft()"
                  result="flowScope.draft" />
    </on-start>

    <view-state id="edit" view="orderForm">
        <transition on="next" to="validate" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <action-state id="validate">
        <evaluate expression="orderActions.validate(flowScope.draft)" />
        <transition on="valid" to="review">
            <set name="flowScope.errorCode" value="null" />
        </transition>
        <transition on="invalid" to="edit">
            <set name="flowScope.errorCode" value="'INVALID_DRAFT'" />
        </transition>
    </action-state>

    <view-state id="review" view="orderReview">
        <transition on="confirm" to="submit" />
        <transition on="back" to="edit" bind="false" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <action-state id="submit">
        <evaluate expression="orderActions.submit(flowScope.draft)" />
        <transition on="success" to="done" />
        <transition on="rejected" to="edit">
            <set name="flowScope.errorCode" value="'ORDER_REJECTED'" />
        </transition>
        <transition on="unavailable" to="recovery">
            <set name="flowScope.errorCode" value="'SERVICE_UNAVAILABLE'" />
        </transition>
    </action-state>

    <view-state id="recovery" view="orderRecovery">
        <transition on="back" to="edit" bind="false" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <end-state id="done">
        <output name="reference" value="flowScope.draft.reference" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

Here, `errorCode` is application-defined orchestration data so views can pick an appropriate response. It is not a built-in Web Flow property and does not automatically populate `MessageContext`. A real application must map it to localized messages or add messages via actions; UI tests must verify that display behavior.

`bind="false"` on back/cancel events expresses the choice not to update the model from request parameters when leaving the screen in that direction. On views with a model, this attribute also skips the corresponding binding and validation step; `validate="false"` only disables validation and does not disable binding. Refer to Suppressing Binding in the [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html).

Because the sample flow has no form model yet, the orchestration tests below do not prove cancellation behavior when a numeric field contains an unparseable string. That scenario must be tested separately with a real view, model, and request binding.

## 5. Organizing Fixtures and Test Doubles

For XML flows, extend `AbstractXmlFlowExecutionTests`, specify the flow resource, and register fake beans. The base class uses the `junit.framework.TestCase` model, requiring a runner compatible with that legacy convention; do not assume a class using JUnit Jupiter alone shares the same lifecycle. See the [AbstractXmlFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html).

The path below is an illustrative location for the application under test. When applying this, point to the production XML so tests protect the exact definition in use.

```java
package com.example.order;

import org.springframework.webflow.engine.builder.support.FlowDefinitionResource;
import org.springframework.webflow.engine.builder.support.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.MockFlowBuilderContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class OrderFlowPathsTests extends AbstractXmlFlowExecutionTests {

    private final StubOrderActions actions = new StubOrderActions();

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory factory) {
        return factory.createFileResource(
                "src/main/webapp/WEB-INF/flows/order/order-flow.xml");
    }

    @Override
    protected void configureFlowBuilderContext(MockFlowBuilderContext context) {
        context.registerBean("orderActions", actions);
    }

    private OrderDraft givenStateWithDraft(String state) {
        setCurrentState(state);
        OrderDraft draft = new OrderDraft("ORDER-TEST", 2);
        getFlowScope().put("draft", draft);
        return draft;
    }

    private void signal(String eventId) {
        MockExternalContext context = new MockExternalContext();
        context.setEventId(eventId);
        resumeFlow(context);
    }

    // Place the test methods from the following sections in this class.

    public static class OrderDraft {
        private final String reference;
        private int quantity;

        public OrderDraft(String reference, int quantity) {
            this.reference = reference;
            this.quantity = quantity;
        }

        public String getReference() {
            return reference;
        }

        public int getQuantity() {
            return quantity;
        }

        public void setQuantity(int quantity) {
            this.quantity = quantity;
        }
    }

    public static class StubOrderActions {
        private String validationOutcome = "valid";
        private String submitOutcome = "success";
        private int submitCalls;
        private int submittedQuantity;
        private OrderDraft submittedDraft;

        public OrderDraft newDraft() {
            return new OrderDraft("ORDER-NEW", 2);
        }

        public String validate(OrderDraft draft) {
            if (draft == null) {
                throw new IllegalArgumentException("draft is required");
            }
            return validationOutcome;
        }

        public String submit(OrderDraft draft) {
            if (draft == null) {
                throw new IllegalArgumentException("draft is required");
            }
            submitCalls++;
            submittedDraft = draft;
            submittedQuantity = draft.getQuantity();
            return submitOutcome;
        }
    }
}
```

The stub controls business outcomes and records received arguments. `submittedQuantity` captures the value at invocation time; keeping only the `submittedDraft` reference is insufficient if that object is mutated later.

Stub outcomes do not replace testing validation algorithms or exception handling in real actions. They allow verifying that the XML routes properly when receiving each defined result.

`MockExternalContext.setEventId(...)` supplies the event for a processing turn; `signal()` creates a fresh context per turn to avoid stale events. Pass `confirm`, not the HTML button name `_eventId_confirm`. Refer to the [MockExternalContext API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/MockExternalContext.html).

The `givenStateWithDraft(...)` helper sets the state directly for branch testing. It does not protect `<on-start>` or prior paths; `setCurrentState(...)` skips normal startup to position the execution for testing. Refer to [FlowExecutionImpl.setCurrentState](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/impl/FlowExecutionImpl.html). Thus, retain start-to-finish tests like P01 and P10–P11.

## 6. Success Group: Verify Both Outcome and Side Effects

P01 starts at the beginning of the flow, passes validation, and confirms:

```java
public void testValidDraftConfirmEndsWithDone() {
    startFlow(new MockExternalContext());
    assertCurrentStateEquals("edit");

    OrderDraft draft = (OrderDraft) getFlowScope().get("draft");
    assertNotNull(draft);

    signal("next");
    assertCurrentStateEquals("review");
    assertEquals(0, actions.submitCalls);

    signal("confirm");

    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("done");
    assertEquals(draft.getReference(),
            getFlowExecutionOutcome().getOutput().get("reference"));
    assertEquals(1, actions.submitCalls);
    assertSame(draft, actions.submittedDraft);
    assertEquals(2, actions.submittedQuantity);
}
```

Asserting "not submitted yet" at `review` guards the boundary between review and confirmation. Asserting the outcome distinguishes successful completion from cancellation. Outputs represent the post-termination contract; do not keep reading flow scope as if the session were still active.

State, execution, and outcome assertion helpers belong to the [AbstractFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html).

A single stub invocation does not prove the database committed properly or that the system prevents duplicate submissions on retried requests. Those properties require tests at the service and corresponding integration layers.

## 7. Error Group: Separate Invalid Data, Rejections, and Service Outages

### P02: Invalid Data

```java
public void testInvalidDraftNextReturnsToEditWithoutSubmitting() {
    OrderDraft draft = givenStateWithDraft("edit");
    actions.validationOutcome = "invalid";

    signal("next");

    assertCurrentStateEquals("edit");
    assertSame(draft, getFlowScope().get("draft"));
    assertEquals("INVALID_DRAFT", getFlowScope().get("errorCode"));
    assertEquals(0, actions.submitCalls);
}
```

This test guards the transition on the `invalid` result. It does not yet test that quantity 0 is actually caught by the validator. To protect that rule, add tests against the real validator/action with invalid data. To protect string-to-number conversion errors, add binding tests with matching requests.

### P03: Service Rejects Request

```java
public void testRejectedSubmissionReturnsToEditWithDraft() {
    OrderDraft draft = givenStateWithDraft("review");
    actions.submitOutcome = "rejected";

    signal("confirm");

    assertFlowExecutionActive();
    assertCurrentStateEquals("edit");
    assertSame(draft, getFlowScope().get("draft"));
    assertEquals("ORDER_REJECTED", getFlowScope().get("errorCode"));
    assertEquals(1, actions.submitCalls);
}
```

Do not assert `submitCalls == 0` here: the request must reach the action to receive the rejection. To prove "no order was created," observe the layer that actually creates orders in an appropriate test; the action counter only shows the action was called.

### P04: Service Cannot Accept Request

```java
public void testUnavailableSubmissionEntersRecoveryWithoutAutomaticRetry() {
    OrderDraft draft = givenStateWithDraft("review");
    actions.submitOutcome = "unavailable";

    signal("confirm");

    assertCurrentStateEquals("recovery");
    assertSame(draft, getFlowScope().get("draft"));
    assertEquals("SERVICE_UNAVAILABLE", getFlowScope().get("errorCode"));
    assertEquals(1, actions.submitCalls);
}
```

A count of 1 verifies the flow does not immediately retry the action within this handling path. The "no order created" contract must be enforced by the action/service layer and tested separately.

If the real action catches a classified exception and returns `unavailable`, add an action test covering that mapping. Having a stub return a string does not prove exception catching works. If the XML uses `on-exception`, have a test double throw the real contract exception and let the engine run the handler; do not substitute an identically named event and treat them as equivalent.

## 8. Back Group: Verify Data and Short Histories

P05 protects leaving `review` to make edits:

```java
public void testReviewBackKeepsDraftWithoutSubmitting() {
    OrderDraft draft = givenStateWithDraft("review");

    signal("back");

    assertCurrentStateEquals("edit");
    assertSame(draft, getFlowScope().get("draft"));
    assertEquals(2, draft.getQuantity());
    assertEquals(0, actions.submitCalls);
}
```

P11 verifies that confirmation after editing uses the updated data:

```java
public void testBackThenEditUsesUpdatedQuantityOnConfirm() {
    startFlow(new MockExternalContext());
    signal("next");
    assertCurrentStateEquals("review");

    signal("back");
    assertCurrentStateEquals("edit");
    OrderDraft draft = (OrderDraft) getFlowScope().get("draft");
    draft.setQuantity(5);

    signal("next");
    assertCurrentStateEquals("review");
    signal("confirm");

    assertFlowExecutionOutcomeEquals("done");
    assertEquals(1, actions.submitCalls);
    assertEquals(5, actions.submittedQuantity);
}
```

Mutating `draft` directly in this test simulates the model after a successful user edit. It verifies model reuse across states, not HTTP request binding.

The flow's `back` event is also not equivalent to the browser Back button. The browser button can involve old execution URLs, snapshots, and replayed requests; that requires dedicated integration scenarios matching the repository and navigation-history configuration.

## 9. Cancel Group: Test on Every Screen Permitting Cancellation

Cancelling from `edit`, `review`, and `recovery` are three distinct transitions, even though all lead to `cancelled`. Use a small helper to keep the tests concise:

```java
private void assertCancelFrom(String state) {
    givenStateWithDraft(state);

    signal("cancel");

    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("cancelled");
    assertEquals(0, actions.submitCalls);
}

public void testCancelFromEdit() {
    assertCancelFrom("edit");
}

public void testCancelFromReview() {
    assertCancelFrom("review");
}

public void testCancelFromRecovery() {
    assertCancelFrom("recovery");
}
```

This helper starts directly on each screen so the initial counter is 0. It does not simulate a failed submission prior to entering `recovery`.

To guard the history "tried to submit, got unavailable, then cancelled," write another short sequence test. The expected count at termination is 1 because the prior attempt occurred; what must be proved is that cancelling does not trigger a second call.

```java
public void testCancelAfterUnavailableDoesNotSubmitAgain() {
    givenStateWithDraft("review");
    actions.submitOutcome = "unavailable";

    signal("confirm");
    assertCurrentStateEquals("recovery");
    assertEquals(1, actions.submitCalls);

    signal("cancel");

    assertFlowExecutionOutcomeEquals("cancelled");
    assertEquals(1, actions.submitCalls);
}
```

Ending a flow with `cancelled` does not automatically roll back an already-committed transaction or cancel external tasks. If the product reserves inventory or resources that must be released, the cancellation contract must define cleanup or compensation with matching assertions.

## 10. Error-Then-Fix Branch: Verify Stale Info Is Cleared on Time

P10 catches an easily overlooked bug: corrected data is valid, yet stale error info clings to the journey.

```java
public void testInvalidThenCorrectedDraftClearsErrorAndCompletes() {
    startFlow(new MockExternalContext());
    actions.validationOutcome = "invalid";

    signal("next");
    assertCurrentStateEquals("edit");
    assertEquals("INVALID_DRAFT", getFlowScope().get("errorCode"));
    assertEquals(0, actions.submitCalls);

    OrderDraft draft = (OrderDraft) getFlowScope().get("draft");
    draft.setQuantity(3);
    actions.validationOutcome = "valid";

    signal("next");
    assertCurrentStateEquals("review");
    assertNull(getFlowScope().get("errorCode"));

    signal("confirm");
    assertFlowExecutionOutcomeEquals("done");
    assertEquals(3, actions.submittedQuantity);
    assertEquals(1, actions.submitCalls);
}
```

With `MessageContext` and binding errors in a real application, message lifecycles differ from an application-managed `errorCode` string. Verify re-rendering and screen transitions against actual configuration rather than inferring everything from clearing this error code.

P09 can be added with the same pattern: start at `recovery`, keep the draft, fire `back`, and assert state `edit` with the draft intact. To test call counts across history, start from `review` and produce `unavailable` first.

## 11. Splitting Classes and Naming After Behaviors to Protect

As the number of tests grows, organize them by responsibility group:

```text
OrderFlowStartupTests
OrderFlowSuccessTests
OrderFlowValidationPathsTests
OrderFlowRecoveryPathsTests
OrderFlowBackPathsTests
OrderFlowCancelPathsTests
```

This is an organizational suggestion, not a mandate to create six classes for a small flow. A single class with clearly named tests remains suitable if easy to read.

Test names should reflect condition, event, and result:

```text
testRejectedSubmissionReturnsToEditWithDraft
testReviewBackKeepsDraftWithoutSubmitting
testCancelAfterUnavailableDoesNotSubmitAgain
```

Do not lump everything into one `testAllPaths()` with multiple conditional blocks. Each test needs an independent execution, stub, and data so it can run alone or in any order.

Share only mechanical setup such as loading XML, registering beans, or creating external contexts. Key choices like `submitOutcome = "rejected"` should appear directly inside the test so readers see what drives the path.

A helper that "automatically navigates to the target screen" can obscure multiple behaviors. Name helpers clearly to show whether they set the state directly or run from the start, and never let setup helpers execute the very operation under test.

## 12. Assessing Coverage Without Mechanically Counting Tests

Java code coverage does not fully reflect transitions in XML. Many tests hitting the same actions can still completely miss a `cancel` event or a `rejected` branch.

Review these checkpoints when building out a test suite:

| Scope | Assessment question |
| --- | --- |
| Transitions | Does every key event and outcome have a test? |
| Conditions | Have both outcomes of key business conditions been triggered? |
| Data | Have drafts, edited data, and outputs been verified? |
| Side effects | Which branches must submit, not submit, or not submit again? |
| Termination | Is `done` distinguished from `cancelled` via outcome? |
| History | Are there tests for back-then-edit and error-then-fix? |
| Binding and views | Are there separate tests for request data, field errors, and rendered content? |
| Sessions and recovery | Are there suitable tests when executions expire or old URLs are reused? |
| Subflows | Have inputs, outputs, and outcomes returned to the parent flow been tested? |

With subflows, you do not need to multiply every child path across every parent flow test. Test the subflow standalone and use a test double for the input/output contract in parent tests, supplemented by key integration scenarios.

A well-organized test suite reveals exactly which path broke, which data is wrong, and which side effect crossed a boundary. A path matrix guides test selection; transparent fixtures make tests trustworthy; assertions on states, data, outcomes, and business calls make conclusions meaningful.
