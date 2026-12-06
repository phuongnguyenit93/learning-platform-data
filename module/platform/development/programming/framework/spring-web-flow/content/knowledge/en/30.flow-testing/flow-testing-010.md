# Verifying End States, Outcomes, and Outputs

A Spring Web Flow test is not strong enough if it merely confirms the application called a service or threw no exceptions. For multi-step journeys, the final result also includes whether the execution actually ended or is still waiting for the user, which branch it ended on, and what data it returned to the caller.

This lesson belongs to the **Flow Testing** chapter of the `SPRING_WEB_FLOW` module. You will test a flow's termination contract via states, events, and transitions; distinguish root flows from subflows; and draw clear boundaries between engine testing, form binding, sessions, and Spring MVC integration.

## 1. Three Questions That Must Be Answered Separately

Suppose an order flow has two outcomes: `completed` and `cancelled`.

| Question | What must be proved | Example |
| --- | --- | --- |
| Has the execution ended? | No active flow session remains in that execution | The user has finished the entire journey |
| What is the outcome? | Exact outcome identifier the caller relies on for downstream logic | `completed`, not `cancelled` |
| What is the output? | Exact public output attributes of the result | `orderId` is `Long`, equal to `401L` |

These three questions catch three distinct bug classes:

- The flow stays paused on the confirmation screen even though the service created the order.
- The flow ends, but a transition routed it to the cancel branch.
- The flow ends on the right branch yet forgot to export `orderId` or mapped from the wrong data source.

The [FlowExecutionOutcome](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/FlowExecutionOutcome.html) object provides `getId()` and `getOutput()`. Treat them as the contract received by the caller when the execution finishes, rather than testing by probing leftover internal data.

## 2. How Are End-States, Events, and Outcomes Related?

An `end-state` terminates the **current flow session**. If it is the root flow, the entire execution terminates. If it is a subflow, control returns to the parent flow and execution can continue. This distinction is documented in the [EndState API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/EndState.html).

```mermaid
flowchart LR
    R[review] -->|confirm| P[placeOrder]
    P -->|success| C[completed: end-state]
    R -->|cancel| X[cancelled: end-state]
```

In the diagram:

- `confirm` is the event sent by the user while at `review`.
- `success` is the action event after creating the order.
- `completed` is the end-state ID and the outcome when the root flow ends there.

Therefore, a test sending `confirm` must not assume the outcome will be `confirm`. Input event names and outcome names can differ completely.

A view-state named `done` is still just a view-state. Even the UI displaying "Completed" does not prove the execution has ended. Verify the execution lifecycle using the appropriate API.

## 3. Distinguishing Not Started, Active, and Ended

The [FlowExecutionContext API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/FlowExecutionContext.html) distinguishes `hasStarted()`, `isActive()`, and `hasEnded()`.

| Lifecycle | `hasStarted()` | `isActive()` | `hasEnded()` | Outcome |
| --- | --- | --- | --- | --- |
| Not started | `false` | `false` | `false` | `null` |
| Started, active | `true` | `true` | `false` | `null` |
| Ended | `true` | `false` | `true` | Has ended execution's outcome |

Do not rely solely on `assertFalse(execution.isActive())` to prove termination: an execution that has never started is also inactive.

In tests using Spring Web Flow's test support classes, express intent directly:

```java
assertFlowExecutionEnded();
assertFlowExecutionOutcomeEquals("completed");
```

If accessing the execution directly, a clear assertion is:

```java
assertTrue(getFlowExecution().hasEnded());
```

While the flow waits for the user in a view-state, it remains active. "Waiting for the next request" does not mean the execution has ended.

## 4. Designing the Output Contract Before Writing Tests

Define the contract for the checkout flow:

| Outcome | Required output | Forbidden output | Side effects |
| --- | --- | --- | --- |
| `completed` | `orderId: Long`, `status: String = CREATED` | `checkoutForm`, `internalToken` | Place order called exactly once in this scenario |
| `cancelled` | `reason: String = USER_CANCELLED` | `orderId`, `checkoutForm`, `internalToken` | Place order not called |

This is an illustrative application-defined contract. The framework neither forces every successful flow to return `orderId` nor automatically blocks you from exporting internal data.

An output check should verify at least attribute name, value, data type, and missing-key rules. For complex data, reference equality alone rarely reflects the contract: assert relevant business fields or use appropriate value comparison.

Distinguish two requirements:

- **Open contract:** the caller requires certain mandatory attributes and tolerates extra attributes.
- **Closed contract:** the key set must match what was published, with no extra attributes exported.

The examples in this lesson use a closed contract to also verify that internal data is not leaked. For internal APIs needing extensibility, teams may choose an open contract and assert only what is actually guaranteed.

## 5. Illustrative XML Flow

Suppose the application has a flow at `src/main/webapp/WEB-INF/flows/checkout/checkout-flow.xml` with the content below. This path is an educational example; when applying it, use your application's real flow.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="review">

    <input name="cartId" type="string" required="true" />

    <view-state id="review">
        <transition on="confirm" to="placeOrder" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <action-state id="placeOrder">
        <evaluate expression="orderService.placeOrder(flowScope.cartId)"
                  result="flowScope.orderId" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed">
        <output name="orderId" value="flowScope.orderId" />
        <output name="status" value="'CREATED'" />
    </end-state>

    <end-state id="cancelled">
        <output name="reason" value="'USER_CANCELLED'" />
    </end-state>
</flow>
```

The sample service returns a `Long`, stored in `flowScope.orderId`. Under the corresponding default result-mapping mechanism, this result yields the action's `success` event. Do not swap the return type for an arbitrary `String` and assume the event stays identical: mapping method return values to events is part of the behavior that must be tested when changing actions. See the [EvaluateAction API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/action/EvaluateAction.html).

Outputs are declared per end-state. A value existing in flow scope does not automatically become an execution output. If you omit the `orderId` output declaration, the service returning `401L` is not enough for the caller to receive that attribute.

The framework's input/output examples are presented in [Spring Web Flow Reference Guide, Input/Output Mapping](https://docs.spring.io/spring-webflow/docs/current/reference/index.html). Here, `value` expressions are written explicitly so readers clearly see each output's source.

## 6. Test Suite for Success and Cancellation Outcomes

`AbstractXmlFlowExecutionTests` loads XML flows and provides start/resume operations. This class extends `junit.framework.TestCase`; the example below uses `public void test...()` methods following that model rather than mixing directly with JUnit Jupiter's test lifecycle.

If the project runs on JUnit Platform, configure an engine compatible with this test style. Check your dependency versions and how your runner discovers tests; a green build with **zero tests discovered** is not proof of correctness.

Illustrative test class:

```java
package example.checkout;

import java.util.Arrays;
import java.util.HashSet;

import org.springframework.webflow.config.FlowDefinitionResource;
import org.springframework.webflow.config.FlowDefinitionResourceFactory;
import org.springframework.webflow.core.collection.AttributeMap;
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.execution.FlowExecutionOutcome;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.MockFlowBuilderContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class CheckoutFlowExecutionTests extends AbstractXmlFlowExecutionTests {

    private final StubOrderService orderService = new StubOrderService();

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createFileResource(
                "src/main/webapp/WEB-INF/flows/checkout/checkout-flow.xml");
    }

    @Override
    protected void configureFlowBuilderContext(
            MockFlowBuilderContext builderContext) {
        builderContext.registerBean("orderService", orderService);
    }

    public void testStartWaitsOnReviewWithoutOutcome() {
        startCheckout();

        assertFlowExecutionActive();
        assertCurrentStateEquals("review");
        assertFalse(getFlowExecution().hasEnded());
        assertNull(getFlowExecutionOutcome());
        assertEquals(0, orderService.calls);
    }

    public void testConfirmEndsWithCompletedAndPublicOutput() {
        startCheckout();
        sendEvent("confirm");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("completed");

        FlowExecutionOutcome outcome = getFlowExecutionOutcome();
        assertNotNull(outcome);
        AttributeMap<Object> output = outcome.getOutput();

        assertTrue(output.contains("orderId"));
        assertTrue(output.get("orderId") instanceof Long);
        assertEquals(Long.valueOf(401L), output.get("orderId"));
        assertEquals("CREATED", output.get("status"));
        assertEquals(new HashSet<String>(Arrays.asList("orderId", "status")),
                output.asMap().keySet());

        assertEquals(1, orderService.calls);
        assertEquals("CART-17", orderService.lastCartId);
    }

    public void testCancelEndsWithoutCreatingOrReturningOrder() {
        startCheckout();

        // Internal data intentionally set to test output boundaries.
        getFlowScope().put("orderId", Long.valueOf(999L));
        getFlowScope().put("checkoutForm", "internal-form-fixture");
        getFlowScope().put("internalToken", "test-only-token");

        sendEvent("cancel");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("cancelled");

        AttributeMap<Object> output = getFlowExecutionOutcome().getOutput();
        assertEquals("USER_CANCELLED", output.get("reason"));
        assertFalse(output.contains("orderId"));
        assertFalse(output.contains("checkoutForm"));
        assertFalse(output.contains("internalToken"));
        assertEquals(new HashSet<String>(Arrays.asList("reason")),
                output.asMap().keySet());

        assertEquals(0, orderService.calls);
    }

    private void startCheckout() {
        LocalAttributeMap<Object> input = new LocalAttributeMap<Object>();
        input.put("cartId", "CART-17");
        startFlow(input, new MockExternalContext());
    }

    private void sendEvent(String eventId) {
        MockExternalContext context = new MockExternalContext();
        context.setEventId(eventId);
        resumeFlow(context);
    }

    public static final class StubOrderService {
        private int calls;
        private String lastCartId;

        public Long placeOrder(String cartId) {
            calls++;
            lastCartId = cartId;
            return Long.valueOf(401L);
        }
    }
}
```

This is an educational code sample and has not been executed in your repository. It assumes Spring Web Flow dependencies, compatible test infrastructure, and the XML resource at the indicated path.

The test infrastructure can use mock views to focus on the engine rather than rendering real templates. Thus, this test does not treat HTML rendering as part of the output contract. See the [AbstractXmlFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html) and [MockFlowBuilderContext API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/MockFlowBuilderContext.html) for definition loading and test dependency registration.

### Bugs Caught by Each Assertion

| Assertion | Bug it can catch |
| --- | --- |
| `assertCurrentStateEquals("review")` after start | Start-state or initial navigation changed |
| `assertFlowExecutionEnded()` after confirm | Flow moved to a view-state instead of an end-state |
| `assertFlowExecutionOutcomeEquals("completed")` | Transition ended on the wrong branch |
| `output.contains("orderId")` | Missing output attribute |
| `instanceof Long` and comparing `401L` | Wrong type or mis-mapped value |
| Comparing key set | Exported extra data outside closed contract |
| `orderService.calls == 0` on cancel | Unintended order creation |
| `lastCartId == CART-17` on confirm | Called service with data from wrong cart |

Using a simple stub keeps tests stable and lets you observe invocations. It does not prove the database committed the order: that is the responsibility of service-layer or appropriate integration tests.

## 7. Do Not Read Active Flow Scope After the Root Flow Ends

The following assertion pattern is flawed in intent:

```java
sendEvent("confirm");
assertFlowExecutionEnded();

// Do not use an active session's flow scope as the post-termination contract.
assertEquals(Long.valueOf(401L), getFlowScope().get("orderId"));
```

Once the root flow ends, there is no active flow session to read normally. Even if a test kept a reference to an old map and could still read the object, that would not prove the output was properly returned.

Verify through the outcome instead:

```java
sendEvent("confirm");
assertFlowExecutionEnded();
assertFlowExecutionOutcomeEquals("completed");

FlowExecutionOutcome outcome = getFlowExecutionOutcome();
assertEquals(Long.valueOf(401L), outcome.getOutput().get("orderId"));
```

Helpers like `getFlowScope()` and `getFlowExecutionOutcome()` are documented in the [AbstractFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html). Choose helpers matching the lifecycle state under test rather than forcing an ended flow to look like a running one.

## 8. Checking Key Absence Differs from Checking Null

If the contract says the cancel branch **does not return** `orderId`, assert key presence:

```java
assertFalse(output.contains("orderId"));
```

Using only the following assertion can miss the distinction between an absent attribute and an attribute mapped to `null`:

```java
assertNull(output.get("orderId"));
```

The [AttributeMap API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/core/collection/AttributeMap.html) provides both `contains(...)` and `get(...)`. Tests should reflect how callers interpret the data, especially when outputs are forwarded to a response or mapped into a parent flow.

For required attributes, you can use `getRequired("orderId", Long.class)` to enforce both presence and type. Then still assert the expected business value.

If `null` is allowed by the contract, document clearly what it means. "No confirmation number yet," "not applicable," and "broken mapping" are different situations; do not let an overly loose assertion accept all three.

## 9. Testing from the Start vs. Testing the End Branch Directly

There are two useful setup approaches, proving different scopes.

### 9.1. Starting from the Start-State

The test suite above calls `startFlow(...)`, verifies the flow pauses at `review`, and then sends events. This covers input passing and the path from the start of the example to its outcomes.

For longer flows, a test can step through address entry, data checks, review, and confirmation. Such tests catch cases where required state was never initialized by earlier steps.

### 9.2. Setting the Waiting State Directly

To isolate a transition near the end, you can add this method to the illustrative test class:

```java
public void testConfirmFromPreparedReviewState() {
    setCurrentState("review");
    getFlowScope().put("cartId", "CART-17");

    sendEvent("confirm");

    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("completed");
    assertEquals(Long.valueOf(401L),
            getFlowExecutionOutcome().getOutput().get("orderId"));
    assertEquals(1, orderService.calls);
}
```

`setCurrentState(...)` is a fixture setup tool, not a traversal of the full journey. This test supplies `cartId` itself, so it does not prove input mapping or prior step actions ran properly. Nor does it prove form binding, validation, or entry actions along the real path.

Prefer placing the fixture in a state waiting for an event, then actually sending the event to drive transitions and actions. Avoid jumping straight to an end-state or manually constructing a `FlowExecutionOutcome("completed", ...)` and claiming you tested the XML flow.

## 10. When a Subflow Ends While the Parent Flow Remains Active

Consider a variant where parent flow `checkout` invokes subflow `payment`. The subflow returns outcome `authorized` along with `paymentReference`; the parent returns the user to `reviewOrder` for the final confirmation step.

Relevant configuration in the parent flow:

```xml
<view-state id="reviewOrder">
    <transition on="pay" to="collectPayment" />
    <transition on="confirm" to="completed" />
</view-state>

<subflow-state id="collectPayment" subflow="payment">
    <input name="cartId" value="flowScope.cartId" />
    <transition on="authorized" to="reviewOrder">
        <set name="flowScope.paymentReference"
             value="currentEvent.attributes.paymentReference" />
    </transition>
    <transition on="cancelled" to="reviewOrder" />
</subflow-state>

<end-state id="completed">
    <output name="paymentReference" value="flowScope.paymentReference" />
</end-state>
```

This is a separate variant from the simple flow above. A real application must enforce preconditions permitting order confirmation; the snippet focuses on the exchange contract with the subflow.

The subflow can declare its end states like this:

```xml
<end-state id="authorized">
    <output name="paymentReference"
            value="flowScope.paymentReference" />
</end-state>

<end-state id="cancelled" />
```

Per the [SubflowState API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/SubflowState.html), the subflow's outcome drives the parent flow's next transition. The parent can extract outputs via the outcome event in the matching transition.

After the subflow returns `authorized`, appropriate assertions in the parent flow test are:

```java
assertFlowExecutionActive();
assertActiveFlowEquals("checkout");
assertCurrentStateEquals("reviewOrder");
assertEquals("PAY-401", getFlowScope().get("paymentReference"));
assertNull(getFlowExecutionOutcome());
```

These assertions assume the fixture registered the parent flow as `checkout`, registered subflow `payment`, and actually drove the subflow to completion. They do not constitute a standalone test you can paste directly into the simple flow's test class.

Only after the parent flow receives the confirmation event and enters its own end-state should you assert:

```java
assertFlowExecutionEnded();
assertFlowExecutionOutcomeEquals("completed");
assertEquals("PAY-401",
        getFlowExecutionOutcome().getOutput().get("paymentReference"));
```

Separate three testing responsibilities:

1. Real subflow tests verify `authorized` and its payment output.
2. Parent flow tests with a stub subflow verify parent mapping and navigation for controlled outcomes.
3. Real parent–child integration tests verify the two real contracts are compatible.

A stub isolates the parent flow's behavior; it does not prove the real subflow returns the exact key name or data type.

## 11. Validation and Error-Recovery Branches Must Not Be Confused with Termination

A flow encountering an error can handle it in several ways. Before writing assertions, decide clearly whether this is a fixable error, a retryable error, or a final unrecoverable outcome.

| Situation | Lifecycle expectation | What to check |
| --- | --- | --- |
| Form missing required field | Remains active | Stays in view-state, has validation error, no outcome yet |
| Service temporarily unavailable, flow allows retry | Remains active at recovery step | Right state, retry data intact, no final output yet |
| User explicitly cancels | Ends per contract | Outcome `cancelled`, no success output |
| Business decision of final rejection | Ends if flow is designed that way | Dedicated outcome like `rejected`, public error output accurate |
| Unhandled exception in flow | Follows runtime/integration error mechanism | Test exception or handler; do not treat as a business outcome |

For example, with a fixture that has active validation, after submitting an invalid form you can assert:

```java
assertFlowExecutionActive();
assertCurrentStateEquals("enterAddress");
assertNull(getFlowExecutionOutcome());
```

These assertions only prove lifecycle and navigation position. Validation tests also need to inspect error codes or messages, and verify the order-creation service has not been called.

After correcting the data and resubmitting, the test should traverse real transitions to the end-state and then check the outcome/output. Never pre-populate success outputs in the fixture for this path: doing so can mask an action failing to generate fresh data after a retry.

For retryable errors, verify that retries do not duplicate side effects using the appropriate business mechanism. Call counts on a stub only describe that test scenario; they do not replace proof of idempotency across multiple requests, snapshots, or application instances.

## 12. Outcomes Do Not Mean Redirects, Views, or HTTP Status Codes

A flow can return outcome `completed`, and then the MVC integration layer decides to redirect to an order details page. These two contracts must be tested at their respective layers:

| Test layer | What it proves | What it does NOT prove alone |
| --- | --- | --- |
| Flow execution test | Transitions, termination, outcome, output with configured dependencies | Proper template rendering, proper cookie/session routing |
| Outcome handler test | Outcome/output translated into the right navigation target | Real engine produces that outcome |
| MVC integration test | Request routed, execution resumed, response/redirect right | Every business branch at storage tier is right |
| Service and data tests | Transactions, persisted data, business consistency | Flow selected the right end-state |

The [FlowHandler API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/mvc/servlet/FlowHandler.html) provides `handleExecutionOutcome(...)` to customize handling flow outcomes in a Servlet environment. Therefore, a redirect URL assertion does not replace an engine outcome assertion, and an outcome assertion does not replace redirect testing.

If testing at the `FlowExecutor` layer, the result is a `FlowExecutionResult`. Check `isEnded()` first, then check `getOutcome().getId()` and outputs. Do not treat a paused key as proof of termination. See the [FlowExecutionResult API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/executor/FlowExecutionResult.html).

## 13. Common Test Design Mistakes

| Weak check | Why bugs can slip through | How to improve |
| --- | --- | --- |
| Only asserting no exception thrown | Flow could be in the wrong state or still waiting | Assert lifecycle, outcome, and output |
| Only checking service was called | Navigation after the call could be wrong | Resume the real flow and assert final result |
| Comparing outcome to input event | Events and outcomes serve different roles | Compare against expected end-state |
| Only checking output holds an object | Could be wrong ID, wrong type, or stale data | Assert specific business properties |
| Reading flow scope after root end | Not the return data contract | Read outputs from the outcome |
| Manually setting output and skipping action | Fails to test data generation source | Let the action run with a controlled stub service |
| Using a stub subflow for every test | Real parent and child contracts can drift | Maintain dedicated child tests and integration tests |
| Testing only the happy path | Cancel or retry might leak success outputs | Test other branches and forbidden attributes |
| Claiming payment committed from outcome | Outcome reflects designed navigation | Test commits/idempotency at the business layer |

A useful heuristic for evaluating test strength is asking: if you change the transition from `completed` to `cancelled`, delete the `orderId` output, or also return `internalToken`, which assertion fails? If you cannot point to a failing assertion, the test is missing part of the contract.

## 14. Practice Exercise

Using the sample flow and test class as a starting point:

1. Rewrite the `completed` and `cancelled` contracts as a table of key names, types, and absence rules.
2. Add a `confirmationCode` output provided by the service, and assert its exact source value rather than merely non-null.
3. Add a `rejected` branch based on an explicit business rule. Verify the flow ends with that outcome and does not export success-branch outputs.
4. Add a retryable error. After the error, verify the execution remains active and the outcome is null; after the successful retry, verify the final output.
5. Create a subflow and test its outputs independently before testing mapping into the parent flow.
6. Add an MVC integration test if the application uses outputs to build a post-completion redirect.

The exercise is complete when each end branch has assertions on lifecycle, outcome ID, and output contract, and continuable branches are not misclassified as ended.

## 15. Self-Check Questions

**Why is `isActive() == false` not enough to prove a flow has ended?**

Because an execution that has not started is also inactive. Use `hasEnded()` or the test harness's termination assertion helper.

**Does a subflow returning `authorized` immediately make the root outcome `authorized`?**

No. The parent flow receives the subflow's outcome to continue routing; the root outcome exists only when the root flow ends.

**If `orderId` is in flow scope, is the caller guaranteed to receive it?**

No. You need the matching output mapping on the end-state the flow actually enters.

**When should you assert the exact entire key set?**

When the key set is part of a closed contract, such as requiring only published fields to be exported. For open contracts, assert mandatory keys and any explicitly forbidden keys per requirements.

**Does a successful outcome prove data was durably saved?**

Not yet. It proves the flow produced the outcome along the tested path. Commits, duplicate handling, and durability require evidence at the business and data-integration layers.

## 16. Reference Documentation

- [EndState](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/EndState.html): terminating a root flow session or subflow.
- [FlowExecutionContext](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/FlowExecutionContext.html): execution lifecycle and outcomes.
- [FlowExecutionOutcome](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/execution/FlowExecutionOutcome.html): identifier and outputs of the final result.
- [AbstractFlowExecutionTests](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html): assertion, start, resume, and state-setup helpers.
- [AbstractXmlFlowExecutionTests](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html): testing XML-defined definitions.
- [AttributeMap](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/core/collection/AttributeMap.html): inspecting output attributes.
- [Spring Web Flow Reference Guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html): input/output mapping, subflow calls, and flow testing examples.

Links using `current` point to the currently published documentation. When implementing the exercises, choose dependencies and documentation matching your application's Spring Web Flow, Spring Framework, and test runner versions.
