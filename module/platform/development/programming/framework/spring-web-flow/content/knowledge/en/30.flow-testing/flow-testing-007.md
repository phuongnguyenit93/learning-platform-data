# Resuming a Flow with an Event

## 1. Simulating a Flow Resume Turn

Spring Web Flow (SWF) manages a multi-step journey using `FlowExecution`. When a flow starts, the engine enters the initial state and usually pauses at a `view-state` waiting for the user. When the user submits a form, the subsequent request carries the execution key and an **event ID** such as `next`, `back`, or `confirm`. Web Flow restores the execution, signals the event to the active state, and resolves a matching transition.

A flow resume test must faithfully simulate this sequence:

1. Start the flow.
2. Assert the initial state.
3. Set the event ID.
4. Resume the current execution.
5. Assert the new state or final outcome.
6. Repeat with the next event if the flow is still active.

Spring Web Flow Test provides `AbstractXmlFlowExecutionTests`, `MockExternalContext`, and helpers such as `startFlow(...)`, `resumeFlow(...)`, and `assertCurrentStateEquals(...)`. This allows verifying the state machine without opening a real browser.

In the `SPRING_WEB_FLOW` module, this testing style verifies that events and transitions behave properly across multi-step journeys involving form binding, validation, subflows, and execution recovery.

## 2. Event ID as the Contract Between View and Flow

An event is a signal sent to the current state. In a view-state, events are typically fired when the user clicks a button or submits a form. The event ID must match the `on` attribute of a transition in the flow definition.

Example:

```xml
<view-state id="enterDetails">
    <transition on="next" to="review" />
    <transition on="cancel" to="cancelled" />
</view-state>
```

The two valid events in this state are `next` and `cancel`. When the user clicks Next, the view sends event ID `next`. The engine looks up the transition with `on="next"` and moves to state `review`.

In Spring MVC integration, the default request parameter name carrying the event ID is `_eventId`. An HTML form might send:

```html
<form method="post">
    <button type="submit" name="_eventId" value="next">Continue</button>
    <button type="submit" name="_eventId" value="cancel">Cancel</button>
</form>
```

This parameter name can be changed via `eventIdParameterName` on `MvcViewFactoryCreator`. In tests, `MockExternalContext.setEventId("next")` sets the event directly, keeping the test focused on the contract between events and transitions without testing how a browser serializes buttons.

**Event IDs are case-sensitive.** If a transition declares `on="next"`, the test must dispatch `next`, not `Next` or `continue`.

## 3. Sample Flow for Practice

We will use a minimal order flow with three steps: entering details, reviewing, and finishing.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="enterDetails">

    <view-state id="enterDetails">
        <transition on="next" to="review" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <view-state id="review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

The flow has two end-states so tests can distinguish completion from cancellation. An execution can traverse:

```mermaid
stateDiagram-v2
    [*] --> enterDetails
    enterDetails --> review: next
    enterDetails --> cancelled: cancel
    review --> enterDetails: back
    review --> completed: confirm
    completed --> [*]
    cancelled --> [*]
```

Corresponding view templates must be configured when running through real MVC. For execution tests, what matters is that the flow definition loads and transitions use the right event IDs.

## 4. Adding Spring Web Flow Test to the Test Classpath

With Maven, add the test module matching your Spring Web Flow version:

```xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-webflow-test</artifactId>
    <version>${spring-webflow.version}</version>
    <scope>test</scope>
</dependency>
```

If the project does not already manage JUnit via another dependency, add JUnit in a version matching your build setup. Web Flow 2.x test base classes follow the JUnit 3 style; the examples below use `test...` methods for compatibility with that runner model.

Do not mix versions of `spring-webflow` and `spring-webflow-test`. Both artifacts must share the same version line to avoid `NoSuchMethodError`, `ClassNotFoundException`, or test helper contract mismatches.

## 5. Creating a Test Class with AbstractXmlFlowExecutionTests

`AbstractXmlFlowExecutionTests` loads flow definitions from XML. The test class provides the file path via `getResource(...)`, then uses helpers to start and resume executions.

Example:

```java
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;
import org.springframework.webflow.test.execution.FlowDefinitionResource;
import org.springframework.webflow.test.execution.FlowDefinitionResourceFactory;

public class CheckoutFlowExecutionTests
        extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createFileResource(
            "src/main/webapp/WEB-INF/flows/checkout/checkout.xml"
        );
    }
}
```

The path above is an example for a WAR application keeping XML flows in `src/main/webapp`. If the project stores flows on the classpath, use the matching resource factory method, such as a classpath resource. Tests must point to the exact flow definition file under test.

When a flow requires beans, converters, or services, configure the flow builder context in the test fixture via the base class's `configureFlowBuilderContext(...)` hook or use a registry suited to your project. Avoid accidentally replacing a real service with a mock if your goal is integration testing with the real service.

## 6. Starting the Flow and Asserting the Initial State

Before sending an event, the test must start the execution. `startFlow(context)` launches the flow with the supplied `MockExternalContext`.

```java
public void testStartAtEnterDetails() {
    MockExternalContext context = new MockExternalContext();

    startFlow(context);

    assertCurrentStateEquals("enterDetails", context);
}
```

This test confirms the flow definition loads, the right start state is selected, and execution pauses at the expected state. If the flow starts in the wrong state or fails inside an `on-start` action, the test fails before any event is sent. This separates startup errors from transition errors.

## 7. Sending an Event and Resuming Execution

This is the core sequence:

```java
public void testNextEventMovesToReview() {
    MockExternalContext context = new MockExternalContext();

    startFlow(context);
    assertCurrentStateEquals("enterDetails", context);

    context.setEventId("next");
    resumeFlow(context);

    assertCurrentStateEquals("review", context);
}
```

Meaning of each step:

1. `new MockExternalContext()` creates a mock external context for the interaction turn.
2. `startFlow(context)` launches the root flow and execution pauses at `enterDetails`.
3. `setEventId("next")` simulates the user sending the `next` event.
4. `resumeFlow(context)` resumes the started execution and processes the event.
5. `assertCurrentStateEquals("review", context)` confirms the transition moved the flow to the target state.

`resumeFlow(...)` does not start a new flow. It continues the execution already created by the test fixture. Calling `startFlow(...)` again creates a brand-new journey and stops testing the previous execution's transition.

## 8. Resuming Multiple Times Across Multiple Events

A journey can span multiple requests. Send events in the right sequence and assert the state after each resume:

```java
public void testCompleteBookingJourney() {
    MockExternalContext context = new MockExternalContext();

    startFlow(context);
    assertCurrentStateEquals("enterDetails", context);

    context.setEventId("next");
    resumeFlow(context);
    assertCurrentStateEquals("review", context);

    context.setEventId("back");
    resumeFlow(context);
    assertCurrentStateEquals("enterDetails", context);

    context.setEventId("next");
    resumeFlow(context);
    assertCurrentStateEquals("review", context);

    context.setEventId("confirm");
    resumeFlow(context);
    assertFlowExecutionEnded("completed", context);
}
```

This test exercises navigation in both directions:

- `next` moves the flow from `enterDetails` to `review`.
- `back` moves the flow back to `enterDetails`.
- The user can send `next` again after making edits.
- `confirm` terminates the root execution with outcome `completed`.

Do not assert only at the very end. When a flow has multiple transitions, asserting after each event pinpoints which exact event sent the flow down the wrong branch.

## 9. Verifying the Outcome When the Flow Ends

When an event leads to an end-state, use `assertFlowExecutionEnded(...)` to confirm the execution terminated with the expected outcome.

```java
public void testCancelEndsFlowWithCancelledOutcome() {
    MockExternalContext context = new MockExternalContext();

    startFlow(context);
    context.setEventId("cancel");
    resumeFlow(context);

    assertFlowExecutionEnded("cancelled", context);
}
```

The outcome is the end-state's ID. In this example, `cancelled` and `completed` both end the flow but carry different meanings. Checking the outcome prevents a bug where the flow takes the wrong branch yet still terminates, passing a test that only checks whether execution ended.

If you need to verify output data returned by the flow, use the test fixture's assertion/API or inspect output mapping via the execution context. Do not infer output data solely from the outcome name.

## 10. Passing Request Parameters Together with an Event

An event ID only tells the flow which action the user chose. Forms typically also send data such as order IDs, check-in dates, or delivery options.

`MockExternalContext` allows adding request parameters to simulate request payload data:

```java
public void testNextEventWithOrderId() {
    MockExternalContext context = new MockExternalContext();

    startFlow(context);

    context.putRequestParameter("orderId", "ORD-2048");
    context.setEventId("next");
    resumeFlow(context);

    assertCurrentStateEquals("review", context);
}
```

The flow can read parameters via `requestParameters` or bind them to the view-state's model. Example:

```xml
<transition on="next" to="review">
    <set name="flowScope.orderId"
         value="requestParameters.orderId" />
</transition>
```

If `orderId` is a domain type, also test conversion and validation to confirm incoming data is processed properly. Merely asserting state `review` does not prove the value bound properly.

When testing form binding, use the exact parameter names sent by the real view. With Spring MVC views, field names may be affected by model binding and binder configuration; do not invent request parameter names that differ from the deployed markup.

## 11. Each Resume Is a New Processing Turn

In a real application, steps typically happen over multiple HTTP requests:

- The first request launches the flow.
- Subsequent requests carry an execution key and event ID.
- The repository locates the corresponding conversation/snapshot.
- The engine restores the execution, signals the event, and processes the transition.
- The response renders the new view along with the continuation key for the next step.

The `startFlow(...)` and `resumeFlow(...)` test helpers abstract away execution key management so tests can focus on flow behavior.

When writing tests at the `FlowExecutor` or repository layer directly, make sure subsequent requests use the exact execution key returned by the previous response. If you construct a fresh `MockExternalContext` for each request, preserve the session map/conversation context needed by the repository to locate the execution. A completely fresh context with a different session map can simulate a different user/session and cause resume to fail because the conversation cannot be found.

Never reuse an execution key that has already terminated to simulate a valid follow-up request. Once the root end-state is reached, the execution is finished; requests carrying an old key represent stale/expired execution scenarios.

## 12. Testing an Event That Matches No Transition

If an event ID matches no transition on the current state, the flow cannot guess what the user intended. Depending on configuration and exception handlers, the engine may throw `NoMatchingTransitionException` or enter a configured error-handling branch.

For example, `review` only declares `back` and `confirm`. If a test sends `delete`, do not expect the flow to automatically jump back to `enterDetails`.

A negative test should verify the application's policy:

```java
import org.springframework.webflow.engine.NoMatchingTransitionException;

public void testUnknownEventIsRejected() {
    MockExternalContext context = new MockExternalContext();

    startFlow(context);
    context.setEventId("next");
    resumeFlow(context);
    assertCurrentStateEquals("review", context);

    context.setEventId("delete");
    try {
        resumeFlow(context);
        fail("Expected an unmatched event to be rejected");
    } catch (NoMatchingTransitionException expected) {
        // Flow has no transition for event delete in state review.
    }
}
```

This test assumes the application lets unmatched-transition exceptions propagate outward. If the flow defines an exception handler or a fallback transition for invalid events, assert the resulting state/outcome per that policy instead of catching the exception directly.

## 13. Testing Validation When an Event Is Dispatched

A form may send the `next` event with invalid data. When validation fails, the flow typically stays in the view-state so the user can fix the input. Tests must assert both the state and the errors, not just that the event was fired.

Example view-state:

```xml
<view-state id="enterDetails" model="booking">
    <transition on="next" to="review" />
</view-state>
```

If the binder/validator detects errors, the transition to `review` must not complete along the success path. Tests should verify:

- The current state remains `enterDetails`.
- `MessageContext` contains errors corresponding to the invalid fields.
- The model does not hold an invalid value silently converted to a fallback.
- A subsequent `next` event with valid data can proceed to `review`.

For custom validators, unit test the validator separately and add a flow execution test confirming the validator is actually invoked during the view-state lifecycle. Do not merely mock the validator and assert it was called without checking the resulting state.

## 14. Testing Subflows: Child Events and Parent Outcomes

A subflow has its own flow session inside the parent flow's execution. When the subflow reaches an end-state, its outcome is returned to the `subflow-state` so the parent flow can select the matching transition.

Example parent flow:

```xml
<subflow-state id="takePayment" subflow="payment">
    <transition on="paid" to="receipt" />
    <transition on="declined" to="review" />
</subflow-state>

<view-state id="receipt">
    <transition on="finish" to="completed" />
</view-state>

<end-state id="completed" />
```

Subflow `payment`:

```xml
<flow start-state="authorize">
    <view-state id="authorize">
        <transition on="success" to="paid" />
        <transition on="failure" to="declined" />
    </view-state>

    <end-state id="paid" />
    <end-state id="declined" />
</flow>
```

A test can proceed step by step:

1. Launch the root flow and send events leading to `takePayment`.
2. Assert the active state belongs to the subflow (`authorize`).
3. Send event `success` to the subflow.
4. Assert the subflow ends with outcome `paid`.
5. Assert the parent flow resumes at `receipt`.
6. Send event `finish` and assert the root execution ends with `completed`.

Do not confuse the child flow's `success` event with the `paid` event received by the parent flow. The parent receives the outcome from the subflow's end-state, and then selects the `on="paid"` transition.

## 15. Common Mistakes When Writing Tests

| Symptom | Common cause | How to resolve |
|---|---|---|
| `resumeFlow(...)` fails to resume | Forgot `startFlow(...)` or execution is no longer active | Start the flow first and check key/session |
| State unchanged after event | Event ID doesn't match `transition on` | Compare exact event name and current state |
| Test always runs a brand-new flow | Called `startFlow(...)` instead of `resumeFlow(...)` | Resume the existing execution |
| Execution not found | New test request dropped required session/conversation state | Reuse the same session map or lifecycle-appropriate test helper |
| Flow definition not found | Wrong path in `getResource(...)` | Check resource path and registry |
| Invalid event crashes test | No transition or exception handler for event | Assert the exception or configure an explicit error branch |
| Test ends but outcome unknown | Only asserted execution ended | Use `assertFlowExecutionEnded(outcome, context)` |
| Validation test still moves to next state | Validator not wired to view-state or test sent valid data | Check binder, validator, and request parameters |
| Subflow takes wrong parent branch | Confused child event with end-state outcome | Assert child state, outcome, and parent state in sequence |
| Test behaves differently across environments | Test dependency version differs from runtime | Align `spring-webflow-test` with `spring-webflow` |

## 16. Minimal Test Suite for a Multi-Step Flow

For the order flow in section 3, a test suite can include:

| Test case | Event | Expected result |
|---|---|---|
| Launch | No event | `enterDetails` |
| Continue | `next` | `review` |
| Back | `back` | `enterDetails` |
| Confirm | `confirm` | Outcome `completed` |
| Cancel | `cancel` | Outcome `cancelled` |
| Unmatched event | `delete` | Exception or error branch per configuration |
| Request parameter | `next` + `orderId` | Expected state and input data |
| Validation failure | `next` + invalid data | Stay in view-state with error messages |
| Subflow success | `success` in payment | Parent receives outcome `paid` |
| Subflow decline | `failure` in payment | Parent receives outcome `declined` |

A strong test suite covers happy paths, backward navigation, cancellation, validation, and errors. It also verifies business side effects are not invoked repeatedly when the same action is submitted multiple times.

## 17. Testing Repeated Events and Side Effects

A user might double-click a button or the browser might resubmit a request. Flow tests should simulate repeated events to verify how the state machine responds.

For example, after `next` moves the flow to `review`, send `next` again. If `review` has no `next` transition, the engine rejects the event per current configuration. This is flow control behavior, not service-layer idempotency.

For operations with side effects like creating orders, reserving inventory, or charging payments:

- Use an idempotency key or unique business reference in the service.
- Check business status before persisting again.
- Test service call counts when events are sent repeatedly.
- Never assume repository locks or transition guards replace database transactions.
- Never rely solely on flow tests to prove concurrency safety; add service/repository-level tests as appropriate.

## 18. Key Takeaways

To resume a flow with an event in tests, start the execution with `startFlow(...)`, set the event ID on `MockExternalContext` with `setEventId(...)`, and call `resumeFlow(...)`. Use `assertCurrentStateEquals(...)` to verify the state after each event and `assertFlowExecutionEnded(...)` to assert the outcome when the root flow finishes.

Every event must match a transition on the active state. Request parameters can accompany events; validation can hold the flow on a view-state; subflows handle their own events and return outcomes via end-states to the parent flow. Verify every step of the journey to pinpoint the exact event that sends a flow down the wrong branch.

### References

- [Spring Web Flow 2.5.1 — Testing](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/html/testing.html) — test support, flow execution tests, and event simulation.
- [Spring Web Flow 2.5.1 — AbstractXmlFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html) — loading XML flow definitions for tests.
- [Spring Web Flow 2.5.1 — AbstractFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html) — launch/resume helpers and state/outcome assertions.
- [Spring Web Flow 2.5.1 — MockExternalContext API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/test/MockExternalContext.html) — setting event IDs, request parameters, and session context in tests.
- [Spring Web Flow 2.5.1 — FlowExecution API](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/api/org/springframework/webflow/execution/FlowExecution.html) — execution lifecycle and active/ended states.
