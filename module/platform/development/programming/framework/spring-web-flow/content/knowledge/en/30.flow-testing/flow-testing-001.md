# Scope of Definition Testing and Navigation Behavior Testing

**Spring Web Flow** organizes multi-step web journeys using **states, events, transitions, and subflows**. Users can enter information on one screen, the system processes several non-visual steps, and then transitions to confirmation or error recovery. Unlike applications with navigation scattered across many Spring MVC controllers, most of a journey's paths are expressed directly in the flow definition.

Therefore, testing needs to answer **two independent yet complementary questions**:

1. **Is the flow definition valid and complete?** For example, does the XML load, are the states declared properly, do transitions point to existing states, and do business events and subflows have clear contracts?
2. **When the flow actually runs, does it follow the right paths?** For example, submitting a valid form moves to the confirmation step, submitting invalid data stays on the form, an action reporting out-of-stock goes back, and a user clicking cancel terminates the flow.

The **Flow Testing** chapter focuses on the **scope of definition testing and navigation behavior testing**, while also directly connecting to form binding, validation, scopes, sessions, Spring MVC integration, and execution recovery on errors.

## 1. Two Layers of Testing and What They Prove

| Criterion | Flow definition testing | Navigation behavior testing |
| --- | --- | --- |
| Target | `FlowDefinition`: structure of states, transitions, actions, inputs, outcomes | `FlowExecution`: a specific run of the flow |
| Inputs | Flow XML/configuration, flow registry, beans, and resources | Flow inputs, events, request parameters, scope data, service results |
| Question | Can the flow be built, reference targets properly, and describe the required branches? | Given a specific scenario, which state does the flow reach and what side effects occur? |
| Result | Definition can be initialized, no invalid target states, clear contracts | Active state, end outcome, model data, error messages, and action invocation counts |
| Limitation | Valid structure does not prove runtime picks the right branch | A few passing scenarios do not prove all transitions are covered |

For example, an XML file might declare:

```xml
<action-state id="reserveInventory">
    <evaluate expression="inventoryAction.reserve(flowScope.order)" />
    <transition on="reserved" to="completed" />
    <transition on="failed" to="technicalError" />
</action-state>
```

This definition can load successfully. However, if the action actually emits an `unavailable` event when stock runs out, the flow **has no matching transition**. Definition testing based on expected event lists can catch this omission during review; execution testing proves what happens when the action returns `unavailable`.

### Distinguishing Testing Levels

| Level | Focus | Example |
| --- | --- | --- |
| Unit test | Isolated logic of converters, validators, and actions | `InventoryAction` returns event `unavailable` |
| Definition test | Loading structure and reviewing navigation contracts | Every important event branch has a target state |
| Flow-execution test | Having the Web Flow engine actually start/resume with events | `unavailable` transitions to `reviewOrder` |
| MVC integration test | HTTP requests, handlers, forms, sessions, flow execution keys, and views | Invalid POST re-renders the input page with messages |
| End-to-end test | Real journey through the browser and required integrations | Enter → confirm → retry → complete |

**Do not use action unit tests to replace flow tests.** Unit tests can prove an action returns the right event string, but only by running through the engine and XML definition do we know whether the target transition is correct.

## 2. Flow Definition, Flow Execution, and External Context

To design tests accurately, it is necessary to distinguish:

- **Flow definition:** a reusable description consisting of states, variables, events, and transitions. Multiple users can execute the same definition.
- **Flow execution:** a single execution instance of a definition, holding the current state, scopes, and state persisted according to configuration.
- **External context:** information outside the engine, including initial inputs, request events, parameters, and web application context.

```mermaid
flowchart TD
    A["Flow definition: checkout"] --> B["Flow execution A"]
    A --> C["Flow execution B"]
    R1["Request event next<br/>quantity=3"] --> B
    R2["Request event cancel"] --> C
    B --> S1["Active state: reviewOrder"]
    C --> S2["End outcome: cancelled"]
```

Two executions running the same definition can reach different outcomes. Therefore, each test must clearly specify the **starting state**, **dispatched event**, **relevant data**, and **expected state/outcome**. Do not share an execution across independent tests, as prior scope data or state can make results depend on execution order.

## 3. Sample Order Flow as the Test Target

Suppose a sales process goes through:

1. `enterDetails`: the user enters the quantity.
2. `checkEligibility`: an automatic action checks purchase eligibility.
3. `reviewOrder`: the user reviews and confirms.
4. `reserveInventory`: an automatic action reserves inventory.
5. `completed`: ends successfully; error branches lead to `notEligible`, `technicalError`, or back to the confirmation screen.

```mermaid
flowchart LR
    A["enterDetails<br/>view"] -->|next| B["checkEligibility<br/>action"]
    B -->|eligible| C["reviewOrder<br/>view"]
    B -->|rejected| D["notEligible<br/>view"]
    C -->|confirm| E["reserveInventory<br/>action"]
    E -->|reserved| F["completed<br/>end"]
    E -->|unavailable| C
    E -->|failed| G["technicalError<br/>view"]
    G -->|retry| E
    C -->|back| A
    A -->|cancel| H["cancelled<br/>end"]
    D -->|edit| A
    G -->|cancel| H
```

Abbreviated XML definition:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="checkoutForm" class="com.example.checkout.CheckoutForm" />

    <view-state id="enterDetails" view="checkout/details"
                model="checkoutForm">
        <binder>
            <binding property="quantity" required="true" />
        </binder>
        <transition on="next" to="checkEligibility" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <action-state id="checkEligibility">
        <evaluate expression="eligibilityAction.check(flowScope.checkoutForm)" />
        <transition on="eligible" to="reviewOrder" />
        <transition on="rejected" to="notEligible" />
    </action-state>

    <view-state id="notEligible" view="checkout/not-eligible">
        <transition on="edit" to="enterDetails" />
    </view-state>

    <view-state id="reviewOrder" view="checkout/review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="reserveInventory" />
    </view-state>

    <action-state id="reserveInventory">
        <evaluate expression="inventoryAction.reserve(flowScope.checkoutForm)" />
        <transition on="reserved" to="completed" />
        <transition on="unavailable" to="reviewOrder" />
        <transition on="failed" to="technicalError" />
    </action-state>

    <view-state id="technicalError" view="checkout/error">
        <transition on="retry" to="reserveInventory" />
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="completed" view="checkout/completed" />
    <end-state id="cancelled" />
</flow>
```

Assume `CheckoutForm` has property `Integer quantity`, a validator checks for a positive quantity, and `eligibilityAction`/`inventoryAction` are Spring beans provided by the application. The XML only describes navigation; domain classes, services, views, and transaction handling must be implemented separately.

An action can return an event:

```java
public Event check(CheckoutForm form) {
    boolean allowed = eligibilityService.canBuy(form.getQuantity());
    return new Event(this, allowed ? "eligible" : "rejected");
}
```

A key point when writing tests is that **the event name returned by the action must match the transition** in the XML. An unhandled Java exception does not automatically turn into a `failed` event.

## 4. Flow Definition Testing: Syntax, Structure, and Contracts

### 4.1. Loading and Building the Definition

First, tests must verify that the flow resource is read and built successfully through the exact configuration used by the application. Points worth checking include:

1. The XML resource is registered with the correct flow ID in the flow registry.
2. The schema, namespace, and XML elements are accepted by the Web Flow version.
3. The start state and target states have defined names, without duplicates or omissions.
4. Transitions reference valid states; end-states have clear outcomes.
5. Expressions, inputs, action beans, and subflow references are configured appropriately for the test context.
6. The form model, bound properties, and scopes are declared intentionally.

**Successfully building the definition does not prove every expression can run.** Some bean calls or condition evaluations only occur when execution passes through a specific state, so flow-execution tests are needed to catch wrong method signatures, data type mismatches, or exceptions.

### 4.2. Viewing the Flow as a Graph

Treat **states as vertices**, **transitions as edges**, and **events/guards as labels**. During review, you can ask:

- From the starting point, which states are **unreachable**?
- Does any action-state emit an expected event that **has no transition**?
- Is there any reachable state without a reasonable exit (other than intentional termination)?
- Do two action-states create an **automatic loop** without a stopping point?
- Can the `completed`, `cancelled`, and technical error branches be reached?
- Do `back`, `edit`, and `retry` branches return to the right step?

Graph analysis helps find overlooked branches. However, an XML inspection tool cannot automatically know **all events a Java service can return**; event contracts must be established and verified with behavioral tests.

### 4.3. Input, Subflow, and Binding Contracts

| Declaration | What to verify |
| --- | --- |
| `<input>` | Name, type, required status, behavior when missing/invalid |
| `<binder>` | Allow only the properties the user is permitted to modify |
| `flowScope` | Variables are initialized before subsequent states reference them |
| `viewScope` / `flashScope` | Data and messages have appropriate lifecycles |
| `<subflow-state>` | Correct subflow, input mapping, and outcome mapping |
| `<end-state>` | Terminates meaningfully and provides necessary outputs to the caller |

In the example, the binder only allows `quantity`. If `CheckoutForm` or an entity has internal fields such as `approved`, `price`, or `paid`, HTTP tests should confirm that the client cannot modify them by submitting extra parameters. Binding protection complements authorization checks in the service layer; it does not replace them.

## 5. Every Navigation Test Should Describe Given–When–Then

A scenario complete enough for others to reproduce includes:

- **Given:** which state the flow is in, what the scopes contain, and which event the mock/fake service will return.
- **When:** which event and parameters the user submits.
- **Then:** which state the flow stops in or which outcome it ends with.
- **And:** scope data, messages, and service invocation counts must be right; unrelated operations have not been executed.

Example:

```text
Given: execution is in enterDetails
       checkoutForm.quantity has no value yet
       eligibilityAction will return Event("eligible")
When:  send Event("next") with quantity="3"
Then:  active state = reviewOrder
       checkoutForm.quantity = Integer(3)
And:   inventoryAction has not been called
```

If a test only checks that `reviewOrder` is rendered, a bug calling `inventoryAction` prematurely or storing the wrong quantity could slip through. Good navigation tests should verify both the **destination** and **side effects along the way**.

### Matrix of Key Scenarios

| Starting state | Event / condition | Expected state or outcome |
| --- | --- | --- |
| Flow start | Start without event | `enterDetails` |
| `enterDetails` | `next`; valid data; `eligible` | `reviewOrder` |
| `enterDetails` | `next`; `rejected` | `notEligible` |
| `enterDetails` | `next`; `quantity=-2` | Stay in `enterDetails`, with validation error |
| `enterDetails` | `next`; `quantity=abc` | Stay in `enterDetails`, with binding error |
| `enterDetails` | `cancel` with invalid form | `cancelled`, no service called |
| `notEligible` | `edit` | `enterDetails` |
| `reviewOrder` | `back` | `enterDetails`, data preserved as designed |
| `reviewOrder` | `confirm`; `reserved` | `completed` |
| `reviewOrder` | `confirm`; `unavailable` | `reviewOrder` and business error message |
| `reviewOrder` | `confirm`; `failed` | `technicalError` |
| `technicalError` | `retry`; next attempt `reserved` | `completed`, no duplicate writes |
| `technicalError` | `cancel` | `cancelled` |

It is not necessary to create all data permutations. Prioritize business-critical events, boundary data, type conversion errors, rare branches, back/cancel operations, and transactions with side effects.

## 6. Testing FlowExecution with Spring Web Flow Test Support

In Spring Web Flow 2.x, the test support library provides classes such as `AbstractXmlFlowExecutionTests`, `AbstractFlowExecutionTests`, and `MockExternalContext`. They help load XML definitions, start flow executions, send events, and inspect the active state. **Exact APIs and how they run with JUnit depend on the version**, so the examples below demonstrate usage patterns and should be cross-checked against the library version used by your project.

```java
// Sketch example with Spring Web Flow 2.x API.
public class CheckoutFlowTests extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createFileResource(
            "src/main/webapp/WEB-INF/flows/checkout/checkout.xml");
    }

    public void testStartFlow() {
        startFlow();
        assertCurrentStateEquals("enterDetails");
    }

    public void testCancelFlow() {
        startFlow();

        MockExternalContext context = new MockExternalContext();
        context.setEventId("cancel");
        resumeFlow(context);

        assertFlowExecutionEnded();
        // Additionally, verify end outcome = "cancelled"
        // according to the assertion API of the version in use.
    }
}
```

This snippet intentionally omits imports, bean configuration, and model/validator setup to focus on three fundamental operations:

1. **Load:** retrieve the definition resource using `getResource`.
2. **Start:** call `startFlow()` and assert the initial state.
3. **Resume:** create an external context with an event, call `resumeFlow(context)`, and assert the result.

For action-states, the test must register the corresponding Spring beans or mocks/fakes in the flow builder context. Avoid running tests against real inventory services or payment systems just to trigger transitions; doing so makes tests slow and flaky.

### Testing with Event-Returning Actions

Suppose `checkEligibility` returns `eligible`. When the user sends `next`, the engine can transition within the same processing turn:

```text
enterDetails --next--> checkEligibility --eligible--> reviewOrder
```

Because `checkEligibility` is an automatic action-state, the assertion **after `resumeFlow` completes** generally needs to check that the active state is `reviewOrder`, not `checkEligibility`. If the action returns `rejected`, the active state must be `notEligible`.

To test branching, provide fake actions that return fixed events. The same XML can be run across three scenarios: success, rejection, and failure. Separate unit tests for the action verify the mapping between service responses and event names, while flow-execution tests verify **how the XML handles those events**.

### What Does Each Test Layer Cover?

Unit tests calling `eligibilityAction.check(...)` directly only prove action logic. Flow tests calling `startFlow` and `resumeFlow` against the real definition cover state transition paths. Integration tests via Spring MVC cover HTTP routing, view rendering, real request binding, and sessions/repositories.

If a JUnit 5 test runner does not automatically discover JUnit 3-style tests from the legacy test support library, use a runner/adapter configuration or a version-compatible test class. Do not assume `test...` method names will always be run by every JUnit engine.

## 7. Testing Binding, Conversion, and Validation Before Transitions

Multi-step flows typically have a `view-state` bound to a model. The `next` event transfers data from HTTP into the model, performs type conversion, and then runs validation according to Web Flow's configuration. Tests need to prove:

| Input and event | Technical result | Navigation result |
| --- | --- | --- |
| `quantity="3"`, `next` | Binds to `Integer(3)` | Proceeds if validator and action agree |
| `quantity="abc"`, `next` | Conversion/binding error | Stays in `enterDetails`, clear message |
| `quantity="-2"`, `next` | Conversion succeeds but validation fails | Stays in `enterDetails` |
| Missing required quantity, `next` | Missing field error per binder/validator | Stays on the form |
| `quantity="abc"`, `cancel` | Binding/validation skipped per configuration | Flow still cancels |

**Conversion differs from validation:** the string `abc` cannot be converted to an integer, whereas `-2` converts to an integer but violates constraints. Both must prevent the `next` transition from reaching the business action. Tests should also verify that the action has not been called when the form is invalid.

In the example XML, the `cancel` transition has:

```xml
<transition on="cancel" to="cancelled"
            bind="false" validate="false" />
```

This allows cancelling the journey even when the current form is invalid. For the `next` transition, if the project uses a Spring `Validator` or Bean Validation, integration tests must prove **the validator is actually invoked by Web Flow**, not merely that the validator class exists.

When testing format errors, inspect `MessageContext` and the messages rendered on the form. Especially for conversion errors, the UI should allow the user to correct the rejected value rather than silently assigning `0` or letting stale error messages persist across valid submissions.

## 8. Testing State, Scopes, and Data Across Multiple Requests

A flow retains data across steps, so navigation tests need to track the model as well:

```text
start → enterDetails
next(quantity=3) → reviewOrder
back → enterDetails
next(quantity=5) → reviewOrder
confirm → reserveInventory → completed
```

After the edit, the inventory service must receive `5`, not `3`. If shipping fees were computed from old data, dependent parts must be re-evaluated according to business rules before completion.

| Scope | Meaning in testing |
| --- | --- |
| `requestScope` | Temporary data must not be assumed to survive into the next request |
| `viewScope` | View data has the proper lifecycle when entering, exiting, and returning to a state |
| `flowScope` | Model and cross-step data persist and update after edits |
| `flashScope` | Short-lived messages display at the exact required moment |
| `conversationScope` | Data shared with subflows appropriately and does not leak between independent journeys |

Beyond active state, verify **service call counts**, updated data, messages, and behavior when the user repeats an event. This is especially important for action-states that save orders, reserve inventory, or process payments.

## 9. Subflows: Testing Input, Output, and Outcome Contracts

Suppose the order flow calls a subflow to verify an address:

```xml
<subflow-state id="verifyAddress" subflow="addressVerification">
    <input name="address" value="flowScope.checkoutForm.address" />
    <transition on="verified" to="reviewOrder" />
    <transition on="rejected" to="enterDetails" />
</subflow-state>
```

For a `subflow-state`, test:

1. **Invocation point:** when the parent flow enters `verifyAddress` and whether it locates the `addressVerification` subflow.
2. **Input mapping:** the subflow receives the right address, data types, and required inputs.
3. **Outcome mapping:** if the subflow ends with `verified`, the parent flow enters `reviewOrder`; if it ends with `rejected`, it returns to `enterDetails`.
4. **Output mapping:** if the subflow returns data via `output`, the parent flow reads the expected values.
5. **Scopes:** data meant to be shared remains available, while subflow-private data is not misused in the parent flow.

Merely checking that the parent flow's XML mentions `addressVerification` is insufficient. Execution tests need to drive the subflow to a specific end-state and verify the parent flow's next state. If the subflow has multiple view-states, also test pause/resume behavior across requests.

## 10. Errors, Retries, Sessions, and Execution Recovery

Tricky branches often appear when the system has partially executed business logic:

- Inventory reservation action returns `unavailable`: returns to `reviewOrder` with an out-of-stock message.
- Inventory reservation action returns `failed`: goes to `technicalError` to retry or cancel.
- Action throws an unhandled exception: handled by the flow/application exception handling mechanism; **does not automatically turn into a `failed` event**.
- User retries after an error: the service must handle duplicate submissions using an **idempotency key** or an appropriate strategy to avoid creating duplicate orders/reservations.

| Scenario | What to verify |
| --- | --- |
| Service returns business event | Correct transition and message view |
| Service throws exception | Exception handling path, not falsely marked successful |
| Second retry | Correct call count and side effects; no duplicate transactions |
| Page refresh after POST | Does not automatically repeat operations with unintended side effects |
| Stale execution key | Application responds appropriately rather than mutating another execution |
| Expired session | Clear recovery behavior/user notification |
| Two concurrent requests | State and transactions remain consistent with configured repository/locking |

`FlowExecutionRepository` determines how executions are stored, restored, and locked based on configuration. Tests must not assume every repository preserves the same key across all requests or permits stepping back to every past snapshot.

A useful integration test starts the flow, captures the execution key, submits to reach `reviewOrder`, sends the next request with a valid key, and verifies the model retains data. Then intentionally submit an expired or rejected key to verify the application's error policy.

**Action-states typically execute synchronously** as the flow passes through the state; if the business operation is a true asynchronous job, separately test submitting the job, storing the tracking ID, and retrieving the result in a later request. Do not assume an action-state automatically turns every long-running operation into a background job.

## 11. Testing Spring MVC and HTTP Integration

Web Flow infrastructure typically integrates with Spring MVC via `FlowHandlerMapping`, `FlowHandlerAdapter`, `FlowExecutor`, and the flow registry. Flow-execution tests verify the engine; HTTP tests confirm requests enter the engine properly:

```mermaid
flowchart TD
    R["HTTP GET / POST"] --> M["Spring MVC mapping + adapter"]
    M --> E["FlowExecutor"]
    E --> F["FlowExecution<br/>state + scopes"]
    F --> O{"Event / outcome"}
    O --> V["Render view + messages"]
    O --> X["Transition / end"]
```

Cases to test at the HTTP level:

1. The flow start URL maps to the right flow ID.
2. Forms send the right event per Web Flow conventions, such as `_eventId_next`.
3. Form parameters bind to the right properties and only permitted properties are updated.
4. Binding/validation errors re-render the form with understandable messages and the user's submitted values.
5. Continuing the journey after a request carries the right execution key and session data.
6. Ending the flow displays the appropriate view/outcome and does not accidentally recreate the order.

If using `MockMvc`, load the appropriate Web Flow configuration into the Spring TestContext. An HTTP test that only mocks a standard controller without running `FlowExecutor` will not prove Web Flow navigation is working.

## 12. Flow Coverage Is Not Line Coverage

Line coverage on Java classes does not show whether every XML branch has been tested. You can measure these coverage dimensions:

| Coverage type | Question |
| --- | --- |
| State coverage | Has every important state been entered? |
| Transition coverage | Has every important event/guard triggered its corresponding transition? |
| Outcome coverage | Has every end path and subflow outcome been tested? |
| Invalid-input coverage | Have key type conversion and validation errors been tested? |
| Recovery coverage | Have technical errors, retries, cancellations, and invalid execution keys been tested? |
| Scope coverage | Does important data remain accurate after back, edit, and multiple requests? |

You do not need to test every combination of events because the count can grow rapidly. Prioritize high-risk business paths, boundary conditions, and recovery transitions. Use parameterized tests for lists of action results; use a separate execution for each case to keep tests independent.

### Common Mistakes

| Mistake | Consequence | How to improve |
| --- | --- | --- |
| Only testing that XML parses | Misses event and action behavior | Run flow-execution tests across real branches |
| Only testing Java actions | Unknown whether flow transitions match events | Test through the engine with fake actions |
| Mocking the flow engine itself | Tests no longer verify state/transition semantics | Use the real engine, mock business dependencies |
| Only asserting view names | Wrong scopes and extra side effects slip through | Assert state, model, messages, and service call counts |
| Not testing cancel on invalid form | Users get stuck on the form | Test `bind="false" validate="false"` |
| Not testing real Java exceptions | Confusing exceptions with the `failed` event | Test exception handling separately |
| Sharing an execution across tests | Order-dependent results, data leaks | Start a fresh execution for each case |
| Using real services in flow logic tests | Slow and flaky tests | Fake service data/responses |
| Ignoring refresh/retry/session | Prone to duplicate transactions in production | Test multiple requests and idempotency |
| Relying only on form validation | Services can still be called directly | Enforce invariants and permissions at the service layer |

## 13. Practice Exercise: Building a Test Suite for the Order Flow

For the flow in section 3, design the following scenarios:

1. **Definition:** load the XML; review the start state, events, and key transitions.
2. **Start:** start the execution, assert state `enterDetails`.
3. **Happy path:** submit a valid quantity, fake `eligible`, assert `reviewOrder`; confirm inventory has not been called.
4. **Rejected:** fake `rejected`, assert `notEligible`; click `edit` to return to the form.
5. **Binding/validation:** try `quantity=abc` and `quantity=-2`; confirm the form keeps the state and services do not run.
6. **Cancel:** submit `cancel` with an invalid form; assert end outcome `cancelled`.
7. **Back/edit:** from `reviewOrder` go back, edit the quantity, and verify the model receives the new value.
8. **Reserve:** fake the events `reserved`, `unavailable`, and `failed`; verify `completed`, `reviewOrder`, and `technicalError` respectively.
9. **Retry:** from `technicalError` send `retry`; ensure the business operation does not produce duplicate data.
10. **HTTP/session:** start the flow via Spring MVC, use the execution key across two requests, and verify binding, messages, and proper recovery.

Each scenario should have **Given–When–Then** along with assertions on events, states, scope data, messages, and dependency call counts. When a test fails, classifying it as an **XML definition**, **Java action**, **binding/validation**, **scope**, or **MVC/session integration** issue helps pinpoint the root cause quickly and fix it in the right place.

Effective flow testing means testing both the **navigation blueprint** and the **behavior of an execution across multiple requests**. A valid definition lets the engine build the journey; testing states, events, and transitions proves the journey properly handles valid data, invalid input, and recoverable errors. Tests for scopes, subflows, sessions, and MVC integration provide the confidence to evolve the application while keeping user paths intact.
