# Starting a Flow and Verifying the Initial State in Spring Web Flow

An order flow might include entering details, reviewing, and confirming. Before testing events like `next` or `confirm`, you need to know whether the flow **starts properly**: whether initial inputs are received, `on-start` actions execute, dependent services are called, and the execution pauses at the right initial state to wait for the user.

Spring Web Flow provides test support for testing **flow execution** directly without standing up an entire Servlet container or opening a browser. For XML flows, `AbstractXmlFlowExecutionTests` lets you load the flow definition, register fake services, start an execution with inputs and `MockExternalContext`, and assert the current state and scope data.

This lesson belongs to the **Flow Testing** chapter of the `SPRING_WEB_FLOW` module. Its content focuses on **starting a flow and verifying the initial state**, while distinguishing flow-engine testing from HTTP/Spring MVC integration testing so you know precisely what each test type proves.

After this lesson, you will be able to:

- Explain what needs to be verified during a flow's initial startup.
- Use `AbstractXmlFlowExecutionTests` to test XML-defined flows.
- Specify flow resources via `FlowDefinitionResourceFactory`.
- Supply initial inputs to `startFlow(input, context)`.
- Use `MockExternalContext` to supply principals, locales, and test environment data.
- Register stub/mock services via `configureFlowBuilderContext`.
- Verify an active execution, the current state, and attributes created in `on-start`.
- Test required inputs, unexpected starting states, and startup errors.
- Distinguish flow execution tests from MVC integration tests and browser end-to-end tests.

## 1. Why Test Right at Startup?

A flow can fail before the user ever sees the first screen. Common causes include:

- A flow input is missing, misnamed, or cannot be type-converted.
- The flow definition fails to load or the initial state is misconfigured.
- A bean invoked by `on-start` is not registered in the test context.
- An initialization action returns invalid data or throws an exception.
- The flow lands in an unexpected state because the first state is an action/decision state that auto-transitions.
- The flow terminates immediately on startup instead of pausing at the expected view-state.

A solid startup test answers at least four questions:

1. **Does the flow start successfully?**
2. **Is the execution still active?**
3. **Which state is the execution paused in?**
4. **Are inputs and initialized data in the right scope with the right types?**

For example, if a registration flow requires `applicationId` to create a draft, asserting `assertCurrentStateEquals("enterDetails")` alone is not enough. The test should also verify `applicationId` was passed into the flow and the draft-creation service was called properly.

## 2. Distinguishing Flow Definition, Flow Execution, and Initial State

Before writing tests, distinguish three concepts:

| Concept | Meaning | In startup testing |
| --- | --- | --- |
| **Flow definition** | Blueprint containing states, transitions, actions, inputs/outputs | Loaded from the XML resource |
| **FlowExecution** | A specific run of a flow definition | Created when calling `startFlow` |
| **Current state** | Active state within an execution | Verified with `assertCurrentStateEquals` |

A flow definition can be started many times. Each `startFlow` call in a test creates a new execution run via the test harness. State assertions check the **run's current state**, not filenames or XML line order.

### First State in XML vs. First State Where Execution Pauses

The first state declared in the flow is the flow's entry point. However, execution does not always pause at that very first element:

- If the first state is a `view-state`, execution typically pauses there to wait for events and render the view.
- If the first state is an `action-state`, the action can run and transition to the next state within the same startup turn.
- If the first state is a `decision-state`, the condition picks a branch and execution continues to another state.
- If the initial path reaches an `end-state`, execution may terminate immediately.

Therefore, tests should verify the **first state where execution actually pauses after startup processing**, typically the first interactive view-state.

## 3. Sample Flow XML Used in Examples

Suppose the `registration` flow takes `applicationId` as input, creates a draft on start, and displays the `enterDetails` screen:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="applicationId" type="long" required="true" />

    <on-start>
        <evaluate expression="registrationService.createDraft(applicationId)"
                  result="flowScope.draft" />
    </on-start>

    <view-state id="enterDetails"
                view="registration/enterDetails">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review" view="registration/review">
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

Key elements:

| Element | Role at startup |
| --- | --- |
| `<input name="applicationId" ... />` | Declares a required flow input and expected data type |
| `<on-start>` | Runs initialization actions when the flow starts |
| `registrationService.createDraft(applicationId)` | Calls the service to create a draft |
| `result="flowScope.draft"` | Stores initialization output in flow scope |
| `view-state id="enterDetails"` | First state waiting for user input |

`registrationService` is an application bean. In flow tests, we register a **stub** with deterministic behavior so tests do not depend on databases or external services.

## 4. Spring Web Flow Test Support

For XML-defined flows, the commonly used class is:

```java
public class RegistrationFlowExecutionTests
        extends AbstractXmlFlowExecutionTests {
}
```

`AbstractXmlFlowExecutionTests` is the test base class for flow execution tests of XML flow definitions. It extends `AbstractExternalizedFlowExecutionTests` and ultimately `AbstractFlowExecutionTests`.

Key capabilities:

| API | Purpose |
| --- | --- |
| `getResource(FlowDefinitionResourceFactory)` | Specifies the XML flow under test |
| `configureFlowBuilderContext(MockFlowBuilderContext)` | Registers stub/mock services and dependencies needed by the flow builder |
| `getModelResources(...)` | Declares parent flow models when the flow inherits definitions |
| `startFlow(input, context)` | Starts execution with input and external context |
| `assertFlowExecutionActive()` | Verifies execution started and has not ended |
| `assertCurrentStateEquals(stateId)` | Verifies the current state |
| `getRequiredFlowAttribute(name)` | Retrieves a required attribute from flow scope |
| `getFlowScope()` | Accesses flow scope to inspect data |

### Flow Tests Without a Browser

The test harness runs the flow engine with a simulated external context. You can test startup, states, inputs, scopes, and action behavior without deploying the application to a Servlet container.

This keeps tests fast and focused on orchestration logic. However, the test harness **does not automatically test**:

- URL mappings in `FlowHandlerMapping`.
- Whether `FlowHandlerAdapter` receives HTTP requests properly.
- Cookies, real sessions, CSRF filters, and authentication filters.
- Whether view resolvers locate JSP/Thymeleaf templates.
- Whether HTML renders properly in a browser.

Those concerns require separate Spring MVC integration tests or end-to-end tests.

## 5. Specifying the XML Flow Resource

`AbstractXmlFlowExecutionTests` requires identifying the flow resource under test. You can use a classpath resource:

```java
@Override
protected FlowDefinitionResource getResource(
        FlowDefinitionResourceFactory resourceFactory) {
    return resourceFactory.createClassPathResource(
            "registration-flow.xml", getClass());
}
```

If the file lives in `src/test/resources/flows/registration-flow.xml`, reference it via the matching classpath location:

```java
@Override
protected FlowDefinitionResource getResource(
        FlowDefinitionResourceFactory resourceFactory) {
    return resourceFactory.createClassPathResource(
            "flows/registration-flow.xml", getClass());
}
```

For flows outside the classpath, use a file resource:

```java
@Override
protected FlowDefinitionResource getResource(
        FlowDefinitionResourceFactory resourceFactory) {
    return resourceFactory.createFileResource(
            "src/main/webapp/WEB-INF/flows/registration/registration.xml");
}
```

Choose whichever fits your build layout. The resource path in the test must point to **the exact flow definition** the application intends to test; do not use a separate test XML copy that happens to share state names while differing from production.

## 6. Registering Stubs/Mocks for Services Called by the Flow

If `on-start` calls an external bean like `registrationService`, the test must provide that bean in the flow builder context:

```java
@Override
protected void configureFlowBuilderContext(
        MockFlowBuilderContext builderContext) {
    builderContext.registerBean(
            "registrationService", registrationService);
}
```

`MockFlowBuilderContext` acts as a service locator for the test environment. `registerBean(name, bean)` registers stubs/mocks so expressions in the flow can resolve beans by name.

### Simple Stub

```java
public class StubRegistrationService {

    private Long lastApplicationId;
    private int createDraftCallCount;

    public ApplicationDraft createDraft(Long applicationId) {
        this.lastApplicationId = applicationId;
        this.createDraftCallCount++;
        return new ApplicationDraft(applicationId);
    }

    public Long getLastApplicationId() {
        return lastApplicationId;
    }

    public int getCreateDraftCallCount() {
        return createDraftCallCount;
    }
}
```

`ApplicationDraft` is an illustrative application-defined model. The stub records the input and call count so tests can verify `on-start` ran with the right data.

Prefer a deterministic stub when only testing flow orchestration. If you need to verify complex interactions, use a mocking framework compatible with your project's test stack. There is no need to connect to a real database just to prove the flow called an initialization service.

## 7. Writing the First Startup Test

Combine the resource, stub, and `MockExternalContext`:

```java
public class RegistrationFlowExecutionTests
        extends AbstractXmlFlowExecutionTests {

    private final StubRegistrationService registrationService =
            new StubRegistrationService();

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createClassPathResource(
                "flows/registration-flow.xml", getClass());
    }

    @Override
    protected void configureFlowBuilderContext(
            MockFlowBuilderContext builderContext) {
        builderContext.registerBean(
                "registrationService", registrationService);
    }

    public void testStartFlowShowsEnterDetails() {
        MutableAttributeMap<Object> input = new LocalAttributeMap<>();
        input.put("applicationId", 42L);

        MockExternalContext context = new MockExternalContext();
        context.setCurrentUser("learner");

        startFlow(input, context);

        assertFlowExecutionActive();
        assertCurrentStateEquals("enterDetails");
        assertEquals(Long.valueOf(42L),
                getRequiredFlowAttribute("applicationId"));
        assertTrue(getRequiredFlowAttribute("draft")
                instanceof ApplicationDraft);
        assertEquals(Long.valueOf(42L),
                registrationService.getLastApplicationId());
        assertEquals(1, registrationService.getCreateDraftCallCount());
    }
}
```

This example uses Spring Web Flow's test support classes; imports and domain classes like `ApplicationDraft` are omitted to focus on the flow test.

### Reading the Test Step by Step

1. `getResource` points to the XML flow the test loads.
2. `configureFlowBuilderContext` registers the `registrationService` bean for the `on-start` expression.
3. `LocalAttributeMap` builds the input map, passing `applicationId = 42L`.
4. `MockExternalContext` simulates the external environment; `setCurrentUser` supplies a principal if expressions or logic reference `currentUser`.
5. `startFlow(input, context)` creates and starts the execution.
6. `assertFlowExecutionActive()` verifies the execution has not terminated.
7. `assertCurrentStateEquals("enterDetails")` verifies execution paused at the first interactive state.
8. The remaining assertions prove the input was received, `on-start` created the draft, and the service received the right ID.

This test verifies **both orchestration state and initialization data**. Only asserting the state without checking flow inputs or initialization actions can let bugs slip through.

## 8. What Does MockExternalContext Provide?

`MockExternalContext` is a mock implementation of `ExternalContext`. It lets you configure environmental details accessible to the flow in tests:

| API | Used for |
| --- | --- |
| `setCurrentUser("learner")` | Supplies the current principal for `currentUser` expressions or flow logic |
| `setLocale(Locale.forLanguageTag("vi-VN"))` | Supplies locale for conversion/formatting |
| `setEventId("next")` | Sets the event ID when resuming a flow in tests |
| `setAjaxRequest(true)` | Simulates an AJAX request when needed |
| `setSessionMap(...)` | Supplies a session attribute map to the context |
| `setRequestMap(...)` | Supplies a request attribute map |
| `setRequestParameterMap(...)` | Supplies a request parameter map |

Locale setup example:

```java
MockExternalContext context = new MockExternalContext();
context.setCurrentUser("learner");
context.setLocale(Locale.forLanguageTag("vi-VN"));
```

**Important limitation:** `setCurrentUser` only sets the principal on the mock external context. It does not run the Spring Security filter chain and does not prove HTTP authentication/authorization is properly configured. Likewise, a mock session map is not equivalent to a real HTTP session spanning multiple requests.

## 9. Deliberately Testing Inputs and on-start

Startup typically involves two data sources:

- **Inputs passed by the caller:** such as `applicationId`.
- **Data initialized by the flow:** such as `draft` created by a service in `on-start`.

Check both groups separately:

| Assertion | What it proves |
| --- | --- |
| `getRequiredFlowAttribute("applicationId")` | Input was mapped into flow scope |
| `getRequiredFlowAttribute("draft")` | Initialization action created data |
| `registrationService.getLastApplicationId()` | Service received the right input |
| `getCreateDraftCallCount() == 1` | Action ran the expected number of times on launch |
| `assertCurrentStateEquals("enterDetails")` | Execution paused at the expected state |

If the flow declares a typed input:

```xml
<input name="applicationId" type="long" required="true" />
```

tests should pass a value of the right type or explicitly verify conversion behavior when passing another type. Do not rely on an arbitrary string ID and check only the state; conversion may alter data or fail startup.

### Testing Required Inputs

With `required="true"`, tests need a case where the input is omitted:

```java
public void testStartFlowRejectsMissingApplicationId() {
    MutableAttributeMap<Object> input = new LocalAttributeMap<>();
    MockExternalContext context = new MockExternalContext();

    try {
        startFlow(input, context);
        fail("Flow should reject a missing required input");
    } catch (FlowExecutionException expected) {
        // Startup fails because required input was not provided.
    }
}
```

This is an illustrative example for missing input. The exact exception may be wrapped in `FlowExecutionException` or a specialized exception depending on version and failure point; in real tests, check your version's exception contract rather than relying on fragile message text.

You can also add an invalid-type input case to test conversion. The goal is to confirm the flow **does not enter an interactive state with invalid input**.

## 10. Verifying the Initial State When Startup Has Multiple Steps

Not every flow starts directly at a view-state. For example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <input name="applicationId" type="long" required="true" />

    <action-state id="loadApplication">
        <evaluate expression="registrationService.load(applicationId)"
                  result="flowScope.application" />
        <transition on="success" to="enterDetails" />
    </action-state>

    <view-state id="enterDetails"
                view="registration/enterDetails" />
</flow>
```

When `startFlow` is called:

1. The flow starts at `loadApplication`.
2. Action `registrationService.load` executes.
3. If the outcome is `success`, it transitions to `enterDetails`.
4. Execution pauses at `enterDetails` waiting for interaction.

Therefore, the startup test should assert the final state of the initialization chain:

```java
startFlow(input, context);

assertFlowExecutionActive();
assertCurrentStateEquals("enterDetails");
assertTrue(getRequiredFlowAttribute("application") instanceof Application);
```

If your specific goal is to test the initial action-state, write tests for its action/outcomes or observe it through an appropriate listener/test double. Do not assume `assertCurrentStateEquals("loadApplication")` holds after `startFlow` returns; the action-state may have executed and transitioned onward.

### Decision-State at the Start of a Flow

If a flow starts with a `decision-state`, tests should configure inputs and service results to drive the chosen branch:

```xml
<decision-state id="routeApplication">
    <if test="applicationType == 'PERSONAL'"
        then="personalDetails" else="businessDetails" />
</decision-state>

<view-state id="personalDetails" />
<view-state id="businessDetails" />
```

Two tests with different inputs should assert two different landing states. This proves startup routing logic rather than merely proving the XML parses.

## 11. When a Flow Inherits Definitions or Needs Supporting Resources

If the flow under test inherits from a parent flow or uses states defined in another model resource, the test must declare those model resources:

```java
@Override
protected FlowDefinitionResource[] getModelResources(
        FlowDefinitionResourceFactory resourceFactory) {
    return new FlowDefinitionResource[] {
        resourceFactory.createClassPathResource(
                "flows/shared/common-flow.xml", getClass())
    };
}
```

If a parent flow resource is missing, the test may fail while building the flow even though the child file alone looks valid. This is a **test setup/resource resolution** error, not necessarily a startup logic bug.

For flows calling subflows, stub subflows can be registered in `MockFlowBuilderContext` or the test registry. However, if a test only verifies the initial state before any subflow is invoked, there is no need to wire up the entire subflow journey; only register dependencies actually used during startup.

## 12. What AbstractXmlFlowExecutionTests Does Not Prove

Flow execution tests operate at the flow-engine layer. Do not extrapolate their results to the entire web application.

| What to verify | Flow execution test | MVC integration test |
| --- | --- | --- |
| XML flow loads | Yes | Possible |
| Input mapped on launch | Yes | Possible |
| `on-start` runs and updates scope | Yes | Possible |
| Initial current state is right | Yes | Possible |
| Flow service stub invoked | Yes | Possible |
| `FlowHandlerMapping` resolves flow | No | Yes |
| `FlowHandlerAdapter` dispatches request | No | Yes |
| Launch/resume URLs work | No | Yes |
| Real cookies/HTTP sessions | No | Yes |
| CSRF/filter chains | No | Yes |
| View resolver finds template | No | Yes |
| HTML renders properly in browser | No | Only with browser/E2E tests |

### When Should You Add MockMvc?

If the application configures Spring MVC and you want to test HTTP flow launch requests, add integration tests using `MockMvc` with the application's actual `FlowHandlerMapping`, `FlowHandlerAdapter`, flow executor, and security configuration.

An MVC test can:

1. Send GET to the flow launch URL.
2. Verify the redirect or view response per configuration.
3. Extract the execution URL/key from the response or HTML.
4. Send a follow-up request to resume the execution with the right event.
5. Verify the response, cookies/session, and data state.

Flow tests remain valuable because they isolate orchestration bugs; `MockMvc` adds evidence for HTTP integration. For UIs relying on JavaScript, AJAX, browser history, or JSF components, browser tests may be needed for full verification.

## 13. JUnit and Test Class Organization

`AbstractXmlFlowExecutionTests` currently extends `junit.framework.TestCase`. Therefore, test classes follow JUnit 3 conventions:

- Test methods begin with `test`.
- Assertions can use inherited methods such as `assertTrue`, `assertEquals`, and `fail`.
- Do not assume simply adding JUnit Jupiter's `@Test` annotation is enough to run this test class.

If the project uses JUnit 5, configure a JUnit 3-compatible runner/engine (such as JUnit Vintage if supported by your test stack), or choose another suitable test organization. Check your project's actual dependencies and test engine.

### One Test per Startup Scenario

Do not cram every condition into one method. Split them up:

- `testStartFlowShowsEnterDetails`: valid input, expected initial state.
- `testStartFlowCreatesDraft`: `on-start` calls service and saves draft.
- `testStartFlowRejectsMissingApplicationId`: missing required input.
- `testStartFlowRoutesPersonalApplication`: decision branch for personal type.
- `testStartFlowRoutesBusinessApplication`: decision branch for business type.
- `testStartFlowFailsWhenInitializationServiceThrows`: initialization error handling.

Each test should prepare its own input, context, and stub so it does not depend on leftover state from prior cases.

## 14. Common Errors When Testing Startup

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| Flow resource not found | Wrong classpath/path or resource not copied to test runtime | Check path and build output |
| Flow build fails | Invalid XML, missing bean, missing parent model resource | Read root cause; register required dependencies and resources |
| `assertCurrentStateEquals` fails | Flow landed in another state or auto-transitioned via action/decision | Trace initial state and action outcome |
| Input in flow scope is null | Input omitted or wrong input name | Check `<input>` and `startFlow(input, context)` |
| Input has wrong type | Mismatch with declared type or missing converter | Pass proper type and test conversion separately |
| `on-start` doesn't run as expected | Expression not invoked, bean unregistered, or flow failed to launch | Stub service and check call count |
| Real service called during test | Missing stub/mock or bean resolved from another context | Register exact bean name in builder context |
| Execution already ended | Initial action/decision reached an end-state or outcome | Trace startup path, don't only assert state |
| Principal missing in EL | Forgot `setCurrentUser` or logic uses real security context | Distinguish mock principal from Spring Security integration |
| Tests not executed in JUnit 5 | JUnit 3 `TestCase` not discovered by current engine | Configure JUnit Vintage or compatible runner |
| Startup test passes but launch URL fails | Flow test does not verify MVC handler mapping | Add `MockMvc` integration test |
| State is right but view won't render | Flow test does not use real view resolver | Verify views with MVC/E2E tests |

## 15. Flow Startup Test Matrix

For the registration flow in our example, a minimal startup test suite can cover:

| Scenario | Input/context | Expectation |
| --- | --- | --- |
| Valid input | `applicationId = 42L` | Execution active, paused at `enterDetails` |
| Principal present | `currentUser = learner` | Flow reads principal if logic uses it |
| Locale provided | `vi-VN` | Formatter/conversion receives expected locale |
| `on-start` creates draft | Service stub returns `ApplicationDraft` | `flowScope.draft` has expected type |
| Service receives exact ID | `applicationId = 42L` | Stub records matching argument |
| Missing input | `applicationId` omitted | Startup rejected |
| Invalid input type | Value not convertible to `long` | Startup fails per conversion contract |
| Missing bean | `registrationService` unregistered | Flow build/evaluation fails, caught by test |
| Initialization action error | Stub throws exception | Startup must not be treated as successful |
| Initial action-state | Action returns `success` | Execution pauses at target view-state |
| Initial decision-state | Input selects personal branch | Pauses at `personalDetails` |
| Flow reaches end-state | Startup branch ends immediately | Assert execution ended and matching outcome, not active |

You do not have to test all of these in a single class. Pick cases proportional to the flow's complexity and startup risks.

## 16. Practice Exercise: Testing a Loan Application Startup Flow

Create a `loanApplication` flow with input `customerId`, `on-start` loading a draft, states `enterApplicantDetails` and `reviewApplication`, and end-state `submitted`.

1. Declare `customerId` as a required input of type `long`.
2. In `on-start`, call `loanService.loadDraft(customerId)` and assign the result to `flowScope.application`.
3. Create `LoanFlowExecutionTests` extending `AbstractXmlFlowExecutionTests`.
4. Override `getResource` to load the exact XML flow from the classpath.
5. Register `StubLoanService` in `configureFlowBuilderContext`.
6. Create `MockExternalContext` and set a test principal if the flow uses `currentUser`.
7. Call `startFlow(input, context)` with a valid `customerId`.
8. Assert the execution is active, current state is `enterApplicantDetails`, and `application` exists in flow scope.
9. Verify the service received the exact `customerId` and was invoked the expected number of times during startup.
10. Write separate tests for missing input, wrong type, service throwing an exception, and an initial action-state auto-transitioning to a view-state.
11. If the application uses Spring MVC, add a `MockMvc` test to verify the flow launch URL and actual HTTP response.

**Self-assessment questions:**

- Why should `assertCurrentStateEquals` be paired with `assertFlowExecutionActive`?
- How does `startFlow(input, context)` differ from sending a GET to the launch URL through Spring MVC?
- Why register stub services inside `configureFlowBuilderContext`?
- Does `MockExternalContext.setCurrentUser` prove the Spring Security filter chain authenticated the user?
- If the first state is an `action-state`, must the current state after `startFlow` still be that action-state?
- Why is `setCurrentState` unsuitable for testing the initial startup path?
- What evidence does `getRequiredFlowAttribute("draft")` add beyond confirming the first state?
- When is `getModelResources` needed?
- Why does a passing flow test still not prove view resolvers and HTTP mappings work?

## 17. References

- [Spring Web Flow 4.0.2 API — AbstractXmlFlowExecutionTests](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html): XML flow test class, `getResource`, `configureFlowBuilderContext`, and inherited assertions.
- [Spring Web Flow 4.0.2 API — AbstractFlowExecutionTests](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html): `startFlow`, `assertCurrentStateEquals`, `assertFlowExecutionActive`, flow scope, and test operations.
- [Spring Web Flow 4.0.2 API — MockExternalContext](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/MockExternalContext.html): mock external context for tests.
- [Spring Web Flow 4.0.2 API — MockFlowBuilderContext](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/MockFlowBuilderContext.html): registering stub services and subflows.
- [Spring Web Flow Reference Guide 3.0.1 — Testing Flows](https://docs.spring.io/spring-webflow/docs/3.0.1/reference/#testing-flows): guide to `AbstractXmlFlowExecutionTests`, flow resources, dependencies, startup, and event handling.
- [Spring Web Flow Reference Guide 2.5.1 — Testing flows](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): examples of startup tests with input, `MockExternalContext`, and state assertions.

## Key Takeaways

Startup flow testing must confirm that **execution starts properly, remains active, pauses at the expected state, and receives all initialization data**. For XML flows, `AbstractXmlFlowExecutionTests` lets you specify resources, register stub services, call `startFlow(input, context)`, and assert via `assertCurrentStateEquals`, `assertFlowExecutionActive`, and flow-scope APIs. `MockExternalContext` simulates the external environment for the flow engine without replacing HTTP/Spring Security tests. If a flow begins with an action-state or decision-state, assert the state where execution actually pauses after the startup chain. Pair flow tests with MVC integration tests when verifying launch URLs, handler mappings, sessions, and view rendering.
