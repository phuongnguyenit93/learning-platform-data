# Setting the Current State to Test a Specific Branch

An order flow might consist of entering details, checking inventory, reviewing, confirming, and recovering when a service fails. If every test for the confirmation branch had to start from the first screen, a change in the entry step could break many downstream tests even though the transition under test is still correct.

In the **Flow Testing** chapter of the `SPRING_WEB_FLOW` module, setting the current state helps isolate behavior: given an execution at a specific state with known data and dependencies, what outcome does an event produce? This technique aligns with modeling journeys using states, events, and transitions, while still needing to be paired with startup, binding, validation, and Spring MVC integration tests at their respective boundaries.

## 1. Contract of a Branch Test

A branch test should clearly state four elements:

| Element | Example in the order confirmation step |
| --- | --- |
| Starting state | `review` |
| Preconditions | `order` and `total` present in `flowScope` |
| Stimulus | Event `confirm` |
| Observable result | Flow ends with outcome `done`; service is invoked exactly once |

You can express this goal as a contract:

```text
Given: review + valid draft + calculated total
When:  confirm and service returns accepted
Then:  ends with done, outputs total, and calls service once
```

Setting the state only provides part of the `Given`. The draft, total, user, or other data required by the branch must be explicitly prepared by the fixture.

A test that only calls `setCurrentState("review")` and asserts the state is still `review` mostly tests the setup operation itself. Application behavior starts being verified when the test fires an event and observes the resulting processing.

## 2. Testing APIs and Limitations of Setting State

For XML-defined flows, Spring Web Flow provides `AbstractXmlFlowExecutionTests`. The test class specifies the XML resource with `getResource(...)` and registers stubs or mocks via `configureFlowBuilderContext(...)`. This allows running the flow definition with controlled dependencies without spinning up a servlet container for every branch. See the [AbstractXmlFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html).

Methods commonly used in branch tests:

| Method | Role |
| --- | --- |
| `setCurrentState("review")` | Places the execution at the desired starting state |
| `getFlowScope().put(...)` | Populates data for the active flow session |
| `getViewScope().put(...)` | Populates data scoped to the current view when appropriate |
| `getConversationScope().put(...)` | Populates data shared across the conversation |
| `resumeFlow(context)` | Resumes the flow to handle a simulated request/event |
| `assertCurrentStateEquals(...)` | Checks the state when the execution is still active |
| `assertFlowExecutionEnded()` | Checks that the execution has ended |
| `assertFlowExecutionOutcomeEquals(...)` | Checks the outcome when the execution ends |

These helpers belong to the [AbstractFlowExecutionTests](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html) hierarchy.

### Setting State Is Not Reaching the State Normally

`setCurrentState(...)` can create and activate an execution if one has not yet been initialized. Underneath, it directly sets the session's state, bypassing normal flow startup. It does not execute the sequence of transitions leading to that state, nor does it automatically run the chosen state's entry actions. See the implementation in [FlowExecutionImpl.setCurrentState](https://github.com/spring-projects/spring-webflow/blob/main/spring-webflow/src/main/java/org/springframework/webflow/engine/impl/FlowExecutionImpl.java).

Consequences for the fixture:

- Do not expect `<on-start>` to have created the model.
- Do not expect `<on-entry>` of the starting state to have loaded data.
- Do not expect actions from earlier steps to have populated scope values.
- Do not consider input mapping or prior navigation history to have been tested.

Once the test dispatches an event with `resumeFlow(...)`, actions and transitions that the execution actually traverses are executed. If a transition enters a new state normally, the target state's entry actions are part of the exercised behavior.

## 3. Sample Flow: Testing Branches on the Review Screen in Isolation

In this example, the user can confirm, go back to edit, or cancel at `review`. Confirming goes through `action-state submit`; the service returns `accepted` or `rejected`.

```mermaid
stateDiagram-v2
    [*] --> edit
    edit --> review: next
    review --> edit: back
    review --> submit: confirm
    review --> cancelled: cancel
    submit --> done: accepted
    submit --> review: rejected
    done --> [*]
    cancelled --> [*]
```

Illustrative XML definition:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <on-start>
        <evaluate expression="orderService.newDraft()"
                  result="flowScope.order" />
    </on-start>

    <view-state id="edit" view="orderForm">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review" view="orderReview">
        <on-entry>
            <evaluate expression="orderService.quote(flowScope.order)"
                      result="flowScope.total" />
        </on-entry>
        <transition on="confirm" to="submit" />
        <transition on="back" to="edit" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="submit">
        <evaluate expression="orderService.submit(flowScope.order, flowScope.total)" />
        <transition on="accepted" to="done" />
        <transition on="rejected" to="review" />
    </action-state>

    <end-state id="done">
        <output name="total" value="flowScope.total" />
    </end-state>

    <end-state id="cancelled" />
</flow>
```

The string returned by `orderService.submit(...)` becomes the event for `submit`'s transitions. This is the action result mapping rule described in [Spring Web Flow Reference Guide, Action Outcome Event Mappings](https://docs.spring.io/spring-webflow/docs/current/reference/index.html#action-state-outcome-event-mappings).

This example intentionally focuses on orchestration, so it omits form models, binders, validators, and exception-handling paths. In a real application, those elements must be added per screen contract and tested separately. Here, `rejected` is a normal business result, not a simulation of a handled exception.

The XML file must be the real flow definition the test aims to protect. When applying this to a project, point the test at the production XML rather than copying the XML to a separate test file and testing only the copy.

## 4. Test Suite with Clear Fixtures and Service Stubs

The Java snippet below uses the `public void test...()` convention of the base class extending `junit.framework.TestCase`. The project needs a compatible JUnit setup; if running on JUnit Platform, provide a mechanism for running legacy-style tests, such as the Vintage engine with suitable configuration. Do not add JUnit Jupiter annotations to this class and assume lifecycle and test discovery are automatically compatible. The inheritance hierarchy is shown in the [AbstractXmlFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html).

The path `src/main/webapp/WEB-INF/flows/order/order-flow.xml` below is an illustrative location in an application under test, not a requirement to create extra files while reading this lesson.

```java
package com.example.order;

import java.math.BigDecimal;

import org.springframework.webflow.engine.builder.support.FlowDefinitionResource;
import org.springframework.webflow.engine.builder.support.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.MockFlowBuilderContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class OrderFlowExecutionTests extends AbstractXmlFlowExecutionTests {

    private final StubOrderService orderService = new StubOrderService();

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory factory) {
        return factory.createFileResource(
                "src/main/webapp/WEB-INF/flows/order/order-flow.xml");
    }

    @Override
    protected void configureFlowBuilderContext(MockFlowBuilderContext context) {
        context.registerBean("orderService", orderService);
    }

    private OrderDraft givenReviewReady() {
        setCurrentState("review");

        OrderDraft order = new OrderDraft("ORDER-TEST-01");
        getFlowScope().put("order", order);
        getFlowScope().put("total", new BigDecimal("120000"));
        return order;
    }

    private MockExternalContext event(String eventId) {
        MockExternalContext context = new MockExternalContext();
        context.setEventId(eventId);
        return context;
    }

    public void testReviewConfirmAcceptedEndsFlow() {
        OrderDraft order = givenReviewReady();
        orderService.submitOutcome = "accepted";

        resumeFlow(event("confirm"));

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("done");
        assertEquals(new BigDecimal("120000"),
                getFlowExecutionOutcome().getOutput().get("total"));
        assertEquals(1, orderService.submitCalls);
        assertSame(order, orderService.submittedOrder);
        assertEquals(new BigDecimal("120000"), orderService.submittedTotal);
    }

    public void testReviewConfirmRejectedReturnsToReview() {
        OrderDraft order = givenReviewReady();
        orderService.submitOutcome = "rejected";
        orderService.quotedTotal = new BigDecimal("125000");

        resumeFlow(event("confirm"));

        assertFlowExecutionActive();
        assertCurrentStateEquals("review");
        assertSame(order, getFlowScope().get("order"));
        assertEquals(1, orderService.submitCalls);
        assertEquals(1, orderService.quoteCalls);
        assertEquals(new BigDecimal("120000"), orderService.submittedTotal);
        assertEquals(new BigDecimal("125000"), getFlowScope().get("total"));
    }

    public void testReviewBackPreservesDraftWithoutSubmitting() {
        OrderDraft order = givenReviewReady();

        resumeFlow(event("back"));

        assertCurrentStateEquals("edit");
        assertSame(order, getFlowScope().get("order"));
        assertEquals(0, orderService.submitCalls);
    }

    public void testReviewCancelEndsWithoutSubmitting() {
        givenReviewReady();

        resumeFlow(event("cancel"));

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("cancelled");
        assertEquals(0, orderService.submitCalls);
    }

    public void testNormalEntryCreatesDraftAndCalculatesTotal() {
        startFlow(new MockExternalContext());

        assertCurrentStateEquals("edit");
        assertEquals(1, orderService.newDraftCalls);
        assertNotNull(getFlowScope().get("order"));

        resumeFlow(event("next"));

        assertCurrentStateEquals("review");
        assertEquals(1, orderService.quoteCalls);
        assertEquals(new BigDecimal("120000"), getFlowScope().get("total"));
    }

    public static class OrderDraft {
        private final String reference;

        public OrderDraft(String reference) {
            this.reference = reference;
        }

        public String getReference() {
            return reference;
        }
    }

    public static class StubOrderService {
        private String submitOutcome = "accepted";
        private BigDecimal quotedTotal = new BigDecimal("120000");
        private int newDraftCalls;
        private int quoteCalls;
        private int submitCalls;
        private OrderDraft submittedOrder;
        private BigDecimal submittedTotal;

        public OrderDraft newDraft() {
            newDraftCalls++;
            return new OrderDraft("ORDER-NEW");
        }

        public BigDecimal quote(OrderDraft order) {
            if (order == null) {
                throw new IllegalArgumentException("order is required");
            }
            quoteCalls++;
            return quotedTotal;
        }

        public String submit(OrderDraft order, BigDecimal total) {
            if (order == null || total == null) {
                throw new IllegalArgumentException("order and total are required");
            }
            submitCalls++;
            submittedOrder = order;
            submittedTotal = total;
            return submitOutcome;
        }
    }
}
```

`OrderDraft` and `StubOrderService` are illustrative application-defined types. Real models may have additional attributes, validation constraints, and serialization requirements depending on flow state storage settings. The stub only simulates the contract invoked by the flow definition; it does not test saving orders in a database.

`MockExternalContext.setEventId(...)` supplies the event to the test environment; there is no need to prepend `_eventId_` to the event name passed to the helper. This API differs from button or parameter naming conventions on a real HTML page. See the [MockExternalContext API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/MockExternalContext.html).

## 5. Interpreting Test Results Within the Right Boundaries

### The Accepted Branch

In `testReviewConfirmAcceptedEndsFlow`, the precondition "total already exists" is set up directly because the test starts at `review`. The test simultaneously checks:

- The ending outcome is `done`.
- The output contains the total exported from the flow.
- The service receives the exact draft and amount.
- The service is called only once during the tested request.

One call in a test does not prove the whole system prevents duplicate submissions on browser refresh or retried requests. That requires an idempotency mechanism and tests at the corresponding service boundary.

After an end-state, the flow session has ended. Data to verify should be read from the outcome's output or the call-recording object, rather than attempting to read `getFlowScope()` on an inactive session. Termination and outcome access helpers are provided in [AbstractFlowExecutionTests source](https://github.com/spring-projects/spring-webflow/blob/main/spring-webflow/src/main/java/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.java).

### The Rejected Branch and Re-Entering the State

In `testReviewConfirmRejectedReturnsToReview`, the service receives the prior total `120000`. After the `rejected` result, the flow transitions from `submit` back into `review` along a normal transition, so `<on-entry>` recalculates the total to `125000`.

The two total assertions serve different purposes:

```text
submittedTotal == 120000  → data sent during this confirmation attempt
flowScope.total == 125000 → review screen data after re-entering the state
```

If the test only checks that the final state is `review`, it might miss a failure to recalculate the price or an accidental loss of the draft. Data assertions clarify the branch's recovery behavior.

### The Back and Cancel Branches

For `back`, the key is preserving the draft without submitting the order. For `cancel`, the key is ending with the right outcome without triggering submission side effects.

Negative assertions like `submitCalls == 0` are valuable when guarding a specific business boundary. There is no need to assert every internal call count on every helper simply because the stub can record them.

## 6. Fixtures Must Represent a Reachable State

A good fixture describes valid preconditions for the starting state. For `review`, the example assumes the contract "draft and total already exist." Thus `givenReviewReady()` populates both.

If `total` is omitted, the `submit` action receives incomplete data. For the sample flow, that is a setup mistake when trying to simulate a valid review screen. Do not add a default "recalculate total if null" branch to production code just to make a branch test pass.

However, if real product requirements allow expired or legitimately missing data, write a dedicated test for that contract. For example:

```text
Given: review still exists but the quote has expired
When:  confirm
Then:  do not submit order; recalculate quote or return to review step
```

In that case, the "expired quote" fixture is an intentional test scenario, and the XML/action must implement the corresponding behavior. Never confuse an accidentally incomplete fixture with an intentionally designed recovery scenario.

### Putting Data in the Right Scope

| Data | Appropriate fixture location in example |
| --- | --- |
| Draft spanning multiple states | `getFlowScope().put("order", ...)` |
| Total used on confirmation | `getFlowScope().put("total", ...)` |
| State used only within current view | `getViewScope().put(...)` if the state actually uses view scope |
| Values shared between parent and subflow | Conversation scope or input/output per contract |
| Parameters of a new request | External context's request parameter map |
| Service response results | Configure stub/mock; do not pre-assign results into target state |

Putting values in flow scope does not substitute for binding. If the goal is to test converting string `"3"` from a request into a quantity on the model, build the appropriate request and use matching view/binding configuration; do not pre-populate `3` and conclude binding works.

Temporary request variables must be prepared for the specific resume turn being tested. Do not treat request scope as persistent storage across steps.

## 7. Which States Make Good Starting Points?

A `view-state` is usually a natural starting point because execution is waiting for external interaction. Setting the state there and sending an event simulates a user clicking a button.

For an `action-state`, `decision-state`, or `subflow-state`, placing the cursor directly there does not mean the action ran, the condition evaluated, or the subflow started. To protect orchestration behavior, start from the interactive state immediately preceding them and let the transition enter those states naturally.

In the example, the test starts at `review`, sends `confirm`, and lets the engine pass through `submit`. If a test sets `submit` directly and assumes `orderService.submit(...)` already ran, the test relies on a false lifecycle assumption.

Likewise, `setCurrentState("addressForm")` does not automatically construct a parent/child execution stack just because that name belongs to an address subflow. Testing a subflow independently and testing a parent flow calling a subflow are two different contracts. For the parent/child contract, enter the `subflow-state` via execution or register a fake subflow using the framework's supported mechanism.

Never use `setCurrentState(...)` as a navigation API in production controllers. It is a testing utility for setting up executions; user navigation must still be modeled with events, transitions, and data contracts.

## 8. Combining Branch Tests with Start-to-Finish Tests

The last test in the sample class calls `startFlow(...)` and then dispatches `next`. It covers what the branch tests intentionally skipped: creating the draft and calculating the total when entering `review` through the normal path.

Both groups have complementary responsibilities:

| Testing style | Question answered |
| --- | --- |
| Set `review` directly, send `confirm` | Does the confirmation branch behave properly given known preconditions? |
| `startFlow`, go from `edit` to `review` | Are the review screen's preconditions created properly? |
| Binding and validation tests | Is request data converted, validated, and error-reported properly? |
| Spring MVC and view integration tests | Are HTTP events, flow URLs, and rendering wired properly? |
| Execution or session recovery tests | After session loss, stale snapshots, or execution access errors, does the app respond properly? |

You do not need to turn every branch test into a full journey. Conversely, relying solely on direct state setup leaves a gap: every branch could be green while real users cannot reach that state because initialization is broken.

When important authorization logic or business invariants exist, test them where the application actually enforces them. A fixture that manually inserts "already authorized" data does not prove authentication, authorization, or parameter-tampering protection works.

## 9. Mistakes That Lead to False Conclusions

### Setting an Event on One Context but Resuming with Another

```java
MockExternalContext context = new MockExternalContext();
context.setEventId("confirm");

// Wrong: the context containing the event is not passed to the engine.
resumeFlow(new MockExternalContext());
```

Pass the exact configured `context` into `resumeFlow(context)`. Without the expected event, the state may sit idle or re-render; that is not proof that the confirmation branch ran.

### Forcing the Target State Instead of Triggering Transitions

```java
setCurrentState("review");
getFlowScope().put("order", order);
setCurrentState("done");
```

This does not test `confirm`, does not invoke the order submission action along the state transition, and does not prove the flow ends according to contract. Fire the event and assert the outcome after engine processing.

### Treating Setup Data as a Test Result

If a test assigns `flowScope.total = 120000` and only verifies it is still `120000` without firing an event, the test does not guard price calculation. To test calculation on entering `review`, enter the state via a normal transition like the startup test in the example.

### Overly Permissive Stubs

A stub that accepts `null` and always returns `accepted` can let an incomplete fixture pass tests. The sample stub rejects missing `order` or `total` to catch those mistakes early. That is only a test-double contract check; real business validation must still be tested separately.

### Sharing Mutable State Across Multiple Tests

Do not use `static` stubs or drafts with mutable counters and fields shared across the test suite. In the standard `TestCase` model, each test gets its own instance; if customizing runners or lifecycles, ensure data and dependencies are reset accordingly. Every branch must run independently of execution order.

## 10. Practice Exercise

On the sample flow, design an additional `editQuantity` event at `review` to return to `edit` without submitting the order. The test should:

1. Set the state to `review` and supply valid input data.
2. Send event `editQuantity` via a `MockExternalContext`.
3. Verify state `edit` and that the draft remains intact.
4. Verify the submission service has not been called.
5. Run a separate test from the start to ensure `review` remains reachable through the real journey.

Next, consider adding a service error branch: specify which exception the service throws, which mechanism the flow uses to handle it, and what data must survive recovery. Do not simply change the stub to throw an exception and expect an automatic return to `review` unless the XML defines the matching error-handling contract.

Setting the state is valuable when the fixture accurately reflects preconditions and an event genuinely triggers the behavior under test. The starting state narrows the scope; assertions on states, outputs, data, and side effects determine whether the branch is correct.
