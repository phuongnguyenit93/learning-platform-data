# Testing a Parent Flow with a Stub Subflow

## 1. Why Test a Parent Flow Independently of Its Subflow?

In Spring Web Flow, a parent flow can call a subflow to execute a reusable part of a journey, such as selecting an address, verifying a customer, or choosing a payment method. When the subflow ends, the parent flow receives the completion event and continues along the matching transition. If you test the parent flow using the entire real subflow, a bug inside the subflow can break parent flow tests even when the parent's orchestration logic is completely right.

Using a **stub subflow** lets you test the integration boundary in a controlled way. Instead of running the entire child business workflow, the test registers a substitute flow with the same ID and contract expected by the parent flow. The substitute flow can terminate immediately with `selected`, `cancelled`, or another predetermined outcome.

This approach answers crucial questions:

- Does the parent flow pass the right inputs to the subflow?
- Does the parent flow receive the right end event and pick the right transition?
- If the subflow returns data, does the parent flow receive and use the outputs properly?
- Are cancellation or alternate outcome branches handled properly?
- Does the parent flow preserve its own data and state after the subflow ends?

This lesson belongs to the **Subflows and Reuse** chapter of the **SPRING_WEB_FLOW** module. For multi-step journeys modeled with states, events, transitions, and subflows, testing a parent flow with a stub subflow separates responsibilities, reduces coupling between test suites, and catches integration contract mismatches early.

## 2. Distinguishing Stub Subflows, Mock Services, and Real Subflows

There are three common testing styles, each with its own purpose:

| Testing Approach | Component Replaced | Goal |
| --- | --- | --- |
| Stub subflow (stub flow) | Flow definition invoked by parent flow | Verify parent orchestration, inputs/outputs, and completion events |
| Mock service inside subflow | Services called by the subflow | Test subflow logic without calling external systems |
| Real subflow | Nothing replaced in child flow | Verify end-to-end integration between parent and child flows |

In this lesson, the focus is on stub flows. A stub flow is a small flow definition registered in a test registry under the exact ID used by the parent flow. The stub preserves the external contract of the real subflow while keeping execution minimal and deterministic.

For example, the parent flow invokes `address/select`. In the test environment, the registry can map that ID to a fixture flow that ends immediately with event `selected`. When running the real application, the production registry maps that same ID to the full address-selection flow.

Do not confuse a stub flow with directly mocking `FlowExecutor` or bypassing the subflow mechanism. The goal of the test is to confirm Spring Web Flow actually launches the subflow from the registry, passes data, and processes the completion event. Therefore, swapping the flow definition in the registry mirrors real integration behavior much more faithfully than mocking out the entire engine.

## 3. Identifying the Contract Between Parent Flow and Subflow

Before writing a stub, write down the contract required by the parent flow. The contract typically includes:

1. **Subflow ID:** the name the parent flow uses to look up the child flow.
2. **Inputs:** name, type, and semantics of data passed by the parent flow.
3. **Outputs:** data the parent flow expects back, if any.
4. **End-state IDs:** outcomes that the parent flow handles as events.
5. **Lifecycle:** the conversation scope in which the subflow starts and ends.
6. **Error or cancel conditions:** outcomes requiring going back, retrying, or ending the journey.

For example, a checkout flow calling an address-selection subflow:

| Contract Element | Illustrative Value |
| --- | --- |
| Subflow ID | `address/select` |
| Input | `customerId` |
| Output | `selectedAddressId` |
| Success outcome | `selected` |
| Cancel outcome | `cancelled` |

Input and output names must align across the parent flow, child flow, and stub. End events are also part of the contract: if the parent waits for `selected` while the stub ends with `success`, the expected transition will not fire.

Treat this contract as an API between two flows. The parent flow should depend only on public inputs, outputs, and events, never on internal states, views, or specific services inside the subflow.

## 4. Example Parent Flow Calling a Subflow

Suppose the parent flow has state `selectAddress`, invokes subflow `address/select`, and then moves to `review` if an address is chosen or returns to `shipping` if the user cancels.

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">

    <input name="customerId" type="java.lang.String"/>

    <view-state id="shipping" view="checkout/shipping">
        <transition on="chooseAddress" to="selectAddress"/>
    </view-state>

    <subflow-state id="selectAddress" subflow="address/select">
        <input>
            <input-attribute
                name="customerId"
                value="flowScope.customerId"/>
        </input>

        <transition on="selected" to="review"/>
        <transition on="cancelled" to="shipping"/>
    </subflow-state>

    <view-state id="review" view="checkout/review">
        <transition on="confirm" to="complete"/>
    </view-state>

    <end-state id="complete"/>
</flow>
~~~

The parent flow only needs to know the subflow can end with `selected` or `cancelled`. It does not need to know how many screens the subflow renders, which services it calls, or which internal states it uses.

A success stub can be a minimal XML flow:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="customerId" type="java.lang.String"/>

    <end-state id="selected"/>
</flow>
~~~

This stub accepts input `customerId` and ends immediately with event `selected`. It is enough to test that the parent flow transitions to `review` once the subflow finishes.

To test the cancellation branch, use another fixture with the same input that ends with `cancelled`:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="customerId" type="java.lang.String"/>

    <end-state id="cancelled"/>
</flow>
~~~

Both fixtures preserve the same input contract and differ only in their end outcome. The appropriate fixture can be selected via the test's registry configuration. There is no need to modify the parent flow just to swap simulated outcomes.

## 5. Registering the Stub Subflow in the Test Registry

The parent flow locates the subflow by ID through the `FlowDefinitionRegistry` used by `FlowExecutor`. In tests, create a test-specific registry, register the parent flow, and register the stub under the exact ID referenced by the `subflow` attribute.

Configuration model:

~~~text
Test FlowDefinitionRegistry
    |
    +-- checkout/checkout  -> parent flow under test
    |
    +-- address/select     -> success stub flow
~~~

When running the cancellation branch test, swap the `address/select` fixture with the stub ending at `cancelled`:

~~~text
Test FlowDefinitionRegistry
    |
    +-- checkout/checkout  -> same parent flow
    |
    +-- address/select     -> cancel stub flow
~~~

This is a configuration diagram, not the exact registration syntax of a specific Spring Web Flow version. Depending on how your project builds its registry, fixtures can be registered via XML resources, builders, or Java configuration. What must stay consistent is:

- The parent flow is loaded from the definition under test.
- The stub is registered under the exact subflow ID referenced by the parent flow.
- The test `FlowExecutor` uses this registry.
- The test registry is separate from the production registry so application configuration is never altered.

Do not register two flow definitions with the same ID in the same registry and expect the engine to pick the one you want. Each test should create a clean registry configuration with only one definition for the active subflow ID.

## 6. Verifying Inputs Passed to the Subflow

A minimal stub that terminates immediately proves the parent flow can launch the subflow, but does not prove input values were passed accurately. To verify input mapping, use a test fixture containing an action or probe bean that records the received values.

For example, the stub invokes a probe in the test environment:

~~~xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="customerId" type="java.lang.String"/>

    <action-state id="captureInput">
        <evaluate expression="subflowProbe.capture(customerId)"/>
        <transition on="success" to="selected"/>
    </action-state>

    <end-state id="selected"/>
</flow>
~~~

`subflowProbe` is a bean registered only in tests. Its `capture` method records `customerId` and returns an action result allowing the flow to proceed. How the probe is implemented and what action return type is expected must match your Web Flow version.

In the test, set the parent flow's `customerId` to an easily recognizable value, start the flow, send events to reach `selectAddress`, and assert the probe received the exact value. There is no need to inspect internal states or variables of the child flow directly.

Things to verify:

- The input mapping uses the exact attribute name.
- The expression reads from the right parent flow scope.
- The value has a type compatible with the input declared on the subflow.
- The value is not replaced by a default or data from another execution.

If an input is a large object, consider passing an ID or small DTO instead of an entire entity. The subflow can fetch needed details via a service after checking authorization.

## 7. Verifying Outputs and Completion Events

A subflow may return results to the parent flow, such as `selectedAddressId`. In that case, tests must assert both parts: the completion event is handled properly and the output is stored in the right destination.

The output contract must align on:

- Output name published by the child flow.
- Expression or scope used by the child flow to produce the value.
- Target destination receiving the output in the parent flow.
- Next state or action consuming that value.

You can build a success stub with a fixed value in flow scope and terminate with `selected`. The output mapping on the parent flow's `subflow-state` must match how the child flow publishes its outputs. In the test, assert that the parent flow received the exact fixed ID and that subsequent states can read it.

Do not merely assert that the flow reached `review` and assume output mapping worked. The completion event can route correctly even when outputs are missing or mapped wrongly. Assert output values independently.

If a subflow returns multiple outcomes, use end-state names that express business meaning, such as `selected`, `cancelled`, or `notAvailable`. Avoid a generic `done` event for different outcomes when the parent flow needs to take different branches.

## 8. Test Suite for the Parent Flow

For the address-selection example, you can build this test matrix:

| Scenario | Stub Subflow | Expected Result in Parent Flow |
| --- | --- | --- |
| Address selected successfully | Ends with `selected` | Parent flow transitions to `review` |
| User cancels | Ends with `cancelled` | Parent flow returns to `shipping` |
| Accurate input mapping | Probe captures `customerId` | Received value matches parent flow |
| Accurate output mapping | Stub returns fixed `selectedAddressId` | Parent flow receives exact ID |
| Outcome unsupported by parent | Stub ends with out-of-contract event | Flow handles mismatch error as designed |
| Two independent executions | Same stub with different inputs | Data between executions does not mix |

One passing test does not replace cancellation branch tests. Similarly, testing an unexpected event should not be skipped just because the current production subflow does not emit it yet. Contracts between two flows can evolve over time; tests catch when one side renames an outcome before the other side is updated.

## 9. Example Test Structure

Spring Web Flow testing utilities generally let you start a flow, dispatch events through a mock external context, and assert the active state. Specific class names and helper methods vary by version and project test setup. Below is pseudocode illustrating the test sequence:

~~~java
@Test
void selectedAddressMovesParentToReview() {
    FlowExecutor executor = testExecutorWith(
        parentFlow("checkout/checkout"),
        stubSubflow("address/select", "selected")
    );

    TestFlowSession session = start(executor, "checkout/checkout");
    assertState(session, "shipping");

    sendEvent(session, "chooseAddress");

    assertState(session, "review");
}

@Test
void cancelledAddressSelectionReturnsToShipping() {
    FlowExecutor executor = testExecutorWith(
        parentFlow("checkout/checkout"),
        stubSubflow("address/select", "cancelled")
    );

    TestFlowSession session = start(executor, "checkout/checkout");
    sendEvent(session, "chooseAddress");

    assertState(session, "shipping");
}
~~~

`TestFlowSession`, `start`, `sendEvent`, `assertState`, and the fixture builders in this snippet are illustrative test-helper names, not guaranteed standard Spring Web Flow APIs. When implementing, use the test support for your project's version—such as XML flow test base classes and mock external contexts—and map the steps above to actual helpers.

Each test should focus on one observable behavior. If a single success test simultaneously verifies inputs, outputs, cancellation, sessions, and service errors, pinpointing the cause when it fails becomes difficult. Split tests into small, contract-focused cases.

## 10. Keeping Boundaries Clear Between Parent Flow Tests and Subflow Tests

Stub flows make parent flow tests fast and stable, but they do not prove the internal logic of the real subflow works. You need a separate test suite for the subflow itself.

| Test Suite | Real Components Executed | Replaced Components |
| --- | --- | --- |
| Parent flow tests | Parent flow, engine, transitions, parent scope | Subflow replaced with stub |
| Subflow tests | Child flow, states, actions, child validation | External services/gateways mocked or faked |
| Integration tests | Real parent flow and real child flow | External systems replaced only if needed |
| End-to-end tests | Full application over HTTP and real views | Usually no internal flows replaced |

Do not stuff every subflow business case into parent flow tests. The parent flow only needs to know the public contract. Rules such as validating address fields, filtering addresses by region, or saving an address belong to the subflow and its services.

On the other hand, do not rely solely on stubbed parent tests without any integration test running the real subflow. A stub can accidentally preserve an outdated contract while the real child flow has changed its inputs, outputs, or end-states. A focused set of integration tests catches this contract drift.

## 11. Common Pitfalls When Using Stub Subflows

| Symptom | Likely Cause | Resolution |
| --- | --- | --- |
| Parent flow cannot find subflow | Stub not registered or ID differs from `subflow` attribute | Register the exact ID in the test registry |
| Parent stalls at `subflow-state` | Stub's end-state ID does not match transition event | Use the exact outcome name from the contract |
| Stub input is null | Missing input mapping or wrong attribute name | Check input name, expression, and data type |
| Parent reaches target state but output data is missing | Output mapping unchecked or misnamed | Assert output values separately from target state |
| Test passes alone but fails in full suite | Shared registry or fixture mutated between tests | Create isolated registries or reset config per test |
| Parent test fails due to child service error | Running real child flow in parent orchestration test | Swap flow definition with stub; test service in its own suite |
| Stub always returns success | Only one fixture used for all scenarios | Create fixtures for cancel, unavailable, and other outcomes |
| Tests miss child contract changes | Stub drifted out of sync with public inputs/outputs/end-states | Add contract tests or integration tests running the real flow |

## 12. Maintainable Workflow for Creating Stub Subflows

When testing a new parent flow, follow these steps:

1. **Read the subflow contract.** Record the ID, inputs, outputs, and end-states used by the parent flow.
2. **Create an isolated test registry.** Register the parent flow under test and the subflow fixture under the exact ID.
3. **Create a minimal stub.** The stub should do only what is needed to yield a deterministic outcome.
4. **Test the success branch.** Verify the parent flow receives the event and reaches the right state.
5. **Test cancellation or alternate outcomes.** Verify the matching transitions work.
6. **Verify inputs and outputs.** Use recognizable values and a test probe when needed.
7. **Verify execution isolation.** Run multiple executions with distinct data to catch state leaks.
8. **Maintain separate subflow tests.** Test the real child flow and add integration tests to confirm the contract between both flows remains compatible.

Stubs should not contain real business logic. If you find yourself adding multiple states, conditions, or data queries into a stub, you may be testing too many responsibilities in a single fixture. Keep stubs small and let subflow tests cover internal rules.

## 13. Self-Check

- Why use a stub subflow when testing a parent flow? To isolate parent flow orchestration from internal child flow logic.
- Under which ID must the stub be registered? The exact ID referenced by the parent flow's `subflow` attribute.
- What is the role of a subflow's end-state ID? It becomes the event the parent flow uses to select a transition after the subflow finishes.
- Is checking only the target state enough to prove output mapping works? No. Output values must be asserted separately.
- Are a mock service and a stub flow the same thing? No. A mock service replaces a flow's dependency; a stub flow replaces the invoked flow definition.
- Does a stub prove the real subflow works properly? No. Dedicated child flow tests and integration tests are still required.
- Why must the test registry be isolated? To swap flow definitions within test scope without altering production configuration or affecting other tests.
- Should real business logic be put inside a stub? No. A stub only produces deterministic outcomes matching the public contract.

Testing a parent flow with a stub subflow verifies integration boundaries with clear, repeatable outcomes. Combining stubbed parent tests, isolated subflow tests, and targeted integration tests with real flows lets Spring Web Flow applications reuse journeys while staying testable and maintainable.
