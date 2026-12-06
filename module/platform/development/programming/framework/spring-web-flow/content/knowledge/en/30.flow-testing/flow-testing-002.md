# AbstractXmlFlowExecutionTests and the Test Class Contract

## 1. Why Test an XML Flow Directly?

In **Spring Web Flow**, a registration, checkout, or application approval journey consists of multiple **states**, **events**, **transitions**, and potentially **subflows**. A Spring MVC controller only handles the HTTP entry point; the paths inside the journey are defined in the flow. Therefore, testing individual business services or controllers in isolation is not enough to verify all navigation branches.

`AbstractXmlFlowExecutionTests` is a base class in package `org.springframework.webflow.test.execution`, designed for **loading a flow definition from XML and driving a flow execution in a test**. This class lets you simulate a user starting a flow, sending events, stepping through view-states, and ending the flow without starting a browser or deploying the application to a servlet container.

The contract of a subclass consists of three responsibilities:

1. **Specify the exact XML flow resource** to test via `getResource(FlowDefinitionResourceFactory)`.
2. **Prepare dependencies required by the flow**: services, parent flows, subflows, or mock context setup when needed.
3. **Create test cases describing paths**: start with `startFlow(...)`, send events via `resumeFlow(...)`, and assert states, scopes, or outcomes.

This is the core of the **Flow Testing** chapter: verifying Spring Web Flow's navigation and state mechanisms so bugs in form binding, validation, scope/session management, or execution recovery are caught at the right layer.

## 2. Understanding the Test Class and Inherited API

`AbstractXmlFlowExecutionTests` belongs to an inheritance hierarchy from earlier Spring Web Flow versions:

```text
junit.framework.TestCase
  └── AbstractFlowExecutionTests
      └── AbstractExternalizedFlowExecutionTests
          └── AbstractXmlFlowExecutionTests
              └── CheckoutFlowExecutionTests (the class you write)
```

This has three practical consequences:

- **This is a JUnit 3-style test mechanism**: typical test methods look like `public void testStartFlow()`, and the class inherits assertions like `assertEquals(...)`. Simply adding JUnit Jupiter's `@Test` annotation does not automatically change the base class contract.
- `AbstractXmlFlowExecutionTests` knows how to build a flow from XML, but **you still must implement `getResource(...)`** to point to the specific file.
- Methods like `startFlow`, `resumeFlow`, `getFlowScope`, `assertCurrentStateEquals`, and `assertFlowExecutionOutcomeEquals` come from the superclass. You call them directly in the subclass; do not reimplement a flow engine in the test.

If the project runs tests using **JUnit Platform/JUnit 5**, configure an engine capable of running JUnit 3/4 tests (typically JUnit Vintage), or use another flow testing strategy compatible with the active runner. Check the actual Spring Web Flow, JUnit, and build dependency versions; the examples below use JUnit 3 `test...` methods per the official API.

| Method / hook | Role in test | Required? |
| --- | --- | --- |
| `getResource(FlowDefinitionResourceFactory)` | Returns the XML resource of the flow under test | **Yes** |
| `configureFlowBuilderContext(MockFlowBuilderContext)` | Registers stub/mock beans or customizes the builder context | Only when the flow depends on external components |
| `getModelResources(FlowDefinitionResourceFactory)` | Supplies parent flow model resources when using inheritance | Only when the flow uses inheritance |
| `startFlow(ExternalContext)` | Starts the flow with a simulated external context | Used in full-path tests |
| `startFlow(MutableAttributeMap, ExternalContext)` | Starts the flow and passes input | When the flow accepts input |
| `setCurrentState(String)` | Places the execution into a specific state to test an isolated branch | Optional |
| `resumeFlow(ExternalContext)` | Resumes the execution and processes events/parameters | When testing transitions |
| `assertCurrentStateEquals(String)` | Asserts the current state | Highly recommended |
| `assertFlowExecutionActive()` | Asserts the execution has not ended | When expecting to remain in a view-state |
| `assertFlowExecutionEnded()` | Asserts the execution has ended | When reaching an end-state |
| `assertFlowExecutionOutcomeEquals(String)` | Verifies the outcome of an ended flow | When reaching an end-state |
| `getFlowScope()` / `getRequiredFlowAttribute(...)` | Inspects data stored in flow scope | When the flow manipulates a model or variables |

The class and method names above belong to the Spring Web Flow API; the Java examples use `MockExternalContext` from package `org.springframework.webflow.test`. In newer versions, the test class's core API still reflects the `TestCase` hierarchy, so keep runner discovery in mind.

## 3. Designing the Flow and Resource Layout for Testing

To learn the testing contract, start with a small flow that does not depend on a database or external services. Suppose the `checkout` journey has three choices:

- From `cart`, clicking `continue` moves to `review`.
- From `review`, clicking `back` returns to `cart`; clicking `submit` completes the flow.
- From `cart`, clicking `cancel` cancels the flow.

State diagram:

```mermaid
stateDiagram-v2
    [*] --> cart
    cart --> review: continue
    review --> cart: back
    review --> completed: submit
    cart --> cancelled: cancel
    completed --> [*]
    cancelled --> [*]
```

Place test resources as follows so `createClassPathResource(..., getClass())` locates the XML in the same package as the test class:

```text
src/test/
├── java/com/example/checkout/
│   └── CheckoutFlowExecutionTests.java
└── resources/com/example/checkout/
    └── checkout-flow.xml
```

**`src/test/resources/com/example/checkout/checkout-flow.xml`**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <view-state id="cart" view="checkout/cart">
        <transition on="continue" to="review"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="back" to="cart"/>
        <transition on="submit" to="completed"/>
    </view-state>

    <end-state id="cancelled"/>
    <end-state id="completed"/>
</flow>
```

Because neither end-state declares a view, the test focuses on outcomes rather than JSPs. Web Flow's test harness uses a mock view mechanism, allowing it to traverse view-states without needing `checkout/cart.jsp` or starting a `DispatcherServlet`.

State and event IDs must match exactly between the XML flow and the test. If `on="submit"` is changed to `on="confirm"`, the test contract must also be updated to match the intended behavior.

## 4. Complete Test Class

The example below corresponds to the flow in section 3, using the **JUnit 3 style** of `AbstractXmlFlowExecutionTests`. Each `test...` method is an independent scenario; a standard JUnit 3 runner creates a new test instance per method.

**`src/test/java/com/example/checkout/CheckoutFlowExecutionTests.java`**:

```java
package com.example.checkout;

import org.springframework.webflow.config.FlowDefinitionResource;
import org.springframework.webflow.config.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class CheckoutFlowExecutionTests
        extends AbstractXmlFlowExecutionTests {

    // Required contract: provide the XML definition of the flow under test.
    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createClassPathResource(
                "checkout-flow.xml", getClass());
    }

    public void testFlowStartsAtCart() {
        startFlow(new MockExternalContext());

        assertFlowExecutionActive();
        assertCurrentStateEquals("cart");
    }

    public void testContinueMovesToReview() {
        startFlow(new MockExternalContext());

        MockExternalContext request = new MockExternalContext();
        request.setEventId("continue");
        resumeFlow(request);

        assertFlowExecutionActive();
        assertCurrentStateEquals("review");
    }

    public void testBackReturnsToCart() {
        startFlow(new MockExternalContext());

        MockExternalContext next = new MockExternalContext();
        next.setEventId("continue");
        resumeFlow(next);
        assertCurrentStateEquals("review");

        MockExternalContext back = new MockExternalContext();
        back.setEventId("back");
        resumeFlow(back);
        assertCurrentStateEquals("cart");
        assertFlowExecutionActive();
    }

    public void testSubmitEndsSuccessfully() {
        startFlow(new MockExternalContext());

        MockExternalContext next = new MockExternalContext();
        next.setEventId("continue");
        resumeFlow(next);

        MockExternalContext submit = new MockExternalContext();
        submit.setEventId("submit");
        resumeFlow(submit);

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("completed");
    }

    public void testCancelEndsWithCancelled() {
        startFlow(new MockExternalContext());

        MockExternalContext cancel = new MockExternalContext();
        cancel.setEventId("cancel");
        resumeFlow(cancel);

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("cancelled");
    }

    public void testReviewSubmitInIsolation() {
        // Only tests the review -> completed branch.
        // Does not traverse the full path starting from cart.
        setCurrentState("review");

        MockExternalContext submit = new MockExternalContext();
        submit.setEventId("submit");
        resumeFlow(submit);

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("completed");
    }
}
```

The tests verify **observable behavior** of the flow:

| Scenario | Dispatched event | Verification condition |
| --- | --- | --- |
| Start | No event | Execution is active, state is `cart` |
| Forward | `continue` at `cart` | State is `review` |
| Back | `continue` then `back` | Returns to `cart`, execution remains active |
| Complete | `continue` then `submit` | Execution ends with outcome `completed` |
| Cancel | `cancel` at `cart` | Execution ends with outcome `cancelled` |
| Isolated branch test | Start directly at `review` then `submit` | Outcome `completed` |

**Why use `MockExternalContext.setEventId(...)`?** This method attaches the event name to the simulated request context. When `resumeFlow(context)` is called, the engine reads the event and looks up the matching transition in the current state. This mechanism relies on the mock view factory used by Web Flow's test infrastructure to resolve the event. Merely setting the event on the context does not mean the transition has run; you must call `resumeFlow`.

**Why are both `startFlow` and `setCurrentState` needed?** `startFlow` tests the real path from initialization, including `on-start` actions. `setCurrentState` jumps straight to a target state to test, but can skip initialization or earlier state actions; do not rely solely on this style to conclude the whole journey works.

## 5. XML Loading Contract: getResource(...)

In classpath-based tests, the call:

```java
return resourceFactory.createClassPathResource(
        "checkout-flow.xml", getClass());
```

looks up the resource relative to the test class's package. For example, in section 3, `getClass()` is in package `com.example.checkout`, so the file is loaded from `com/example/checkout/checkout-flow.xml` on the test classpath.

You can also use a file path resource in the project:

```java
@Override
protected FlowDefinitionResource getResource(
        FlowDefinitionResourceFactory factory) {
    return factory.createFileResource(
            "src/main/webapp/WEB-INF/flows/checkout/checkout-flow.xml");
}
```

This is the approach used in the Spring Web Flow reference documentation for XML flows deployed in a webapp. However, `src/main/webapp/...` paths often depend on the test process's working directory; when running from an IDE, another build runner, or CI, check the actual working directory. For exercises or XML flows packaged in test resources, using the classpath is generally more reliable.

**A common mistake:** placing the file at `src/test/resources/flows/checkout.xml` while calling `createClassPathResource("checkout-flow.xml", getClass())`. The two paths do not match. When a test fails with "resource not found", inspect the path on the **runtime test classpath**, rather than guessing from the flow's HTTP URL.

## 6. Registering Mock Beans and Verifying Business Behavior

Real flows often call services in `on-start`, `evaluate`, or action-states. Without providing a bean with the matching name, the XML might load, but execution will fail when evaluating the expression.

Example of a flow calculating a shipping quote on start:

```xml
<!-- Add inside the <flow> element of an appropriate flow. -->
<on-start>
    <evaluate expression="quoteService.currentQuote()"
              result="flowScope.quote"/>
</on-start>
```

In the test subclass, use the `configureFlowBuilderContext(...)` hook to replace external dependencies with a stub returning predictable results:

```java
import org.springframework.webflow.test.MockFlowBuilderContext;

@Override
protected void configureFlowBuilderContext(
        MockFlowBuilderContext builderContext) {
    builderContext.registerBean("quoteService", new StubQuoteService());
}

public static final class StubQuoteService {
    public String currentQuote() {
        return "50.00";
    }
}
```

A test can then assert:

```java
public void testQuoteInitializedOnStart() {
    startFlow(new MockExternalContext());
    assertEquals("50.00", getRequiredFlowAttribute("quote"));
}
```

**The snippets in section 6 are extensions**: they only apply when the flow XML declares `<on-start>` and the test class is updated with `configureFlowBuilderContext` and `StubQuoteService`. The minimal flow XML in section 3 does not call `quoteService`, so it does not need a stub.

Guidelines for building test doubles:

- Register the bean name **to match the expression name in XML**, e.g., `quoteService`.
- Stubs return stable values so states/transitions are predictable; mocks can record call counts and arguments.
- Verify the **outputs of the journey** alongside mock interactions, such as `flowScope.quote` and the next state.
- Do not connect to real databases or APIs if you only want to verify navigation diagrams. Integration tests against real systems need their own testing scope.

## 7. Passing Input, Simulating Requests, and Inspecting Scopes

For flows requiring input, use the `startFlow(input, externalContext)` overload:

```java
import org.springframework.binding.collection.LocalAttributeMap;
import org.springframework.binding.collection.MutableAttributeMap;
import org.springframework.webflow.test.MockExternalContext;

public void testStartWithCustomerId() {
    MutableAttributeMap<Object> input = new LocalAttributeMap<>();
    input.put("customerId", "C-100");

    MockExternalContext context = new MockExternalContext();
    context.setCurrentUser("tester");

    startFlow(input, context);
    assertCurrentStateEquals("cart");
}
```

This only demonstrates passing input. To verify `customerId` appears in flow scope, the XML must also have the corresponding input declaration and mapping, for example:

```xml
<!-- Place directly inside the <flow> element. -->
<input name="customerId" required="false"/>
<on-start>
    <set name="flowScope.customerId" value="customerId"/>
</on-start>
```

Once the input is wired into flow scope, you can assert:

```java
assertEquals("C-100", getRequiredFlowAttribute("customerId"));
```

Do not confuse the **input map** at flow startup with **request parameters** from a form. To simulate a postback with data, create a `MockExternalContext` and add parameters with `putRequestParameter(...)` before calling `resumeFlow(...)`:

```java
MockExternalContext context = new MockExternalContext();
context.putRequestParameter("email", "user@example.com");
context.setEventId("continue");
resumeFlow(context);
```

Note: The `email` parameter is bound to the model only if the view-state has an appropriate `model`/binding; the minimal flow example in section 3 does not define a model. To test form binding and validation, prepare a model, conversion service/validator, and a view-state with `model="..."`, then verify the state is retained on error and transitions forward when data is valid.

| Data under test | How to access in test | What to watch out for |
| --- | --- | --- |
| Flow scope | `getFlowScope()`, `getRequiredFlowAttribute("name")` | Persists throughout the flow execution |
| View scope | `getViewScope()`, `getRequiredViewAttribute("name")` | Tied to the corresponding view-state |
| Conversation scope | `getConversationScope()`, `getRequiredConversationAttribute("name")` | Can be shared across the conversation and subflows |
| Simulated user | `MockExternalContext.setCurrentUser(...)` | Represents the principal for the flow when needed |
| Request parameter | `MockExternalContext.putRequestParameter(...)` | Requires binding to affect the model |
| Ajax flag | `MockExternalContext.setAjaxRequest(true)` | Used to test the flow with an external context marked as Ajax |

These scopes differ from fields on the test subclass. Store user data in `flowScope` or `viewScope` to test the real lifecycle; do not simulate multi-request state with a shared field when the flow already has the corresponding scope.

## 8. Testing Parent Flows and Subflows

### 8.1. Flow XML Using Inheritance

If the XML of the flow under test inherits from a parent flow model, override `getModelResources(...)` to provide the referenced resources:

```java
@Override
protected FlowDefinitionResource[] getModelResources(
        FlowDefinitionResourceFactory factory) {
    return new FlowDefinitionResource[] {
        factory.createClassPathResource(
                "common-flow.xml", getClass())
    };
}
```

The `common-flow.xml` file must exist on the corresponding classpath and contain the needed model definitions. This hook is **not** a way to automatically load every subflow in the application; it is used to construct flow XML from model resources that have an inheritance relationship.

### 8.2. Testing a Parent Flow Calling a Subflow

When a parent flow has `<subflow-state subflow="payment">`, you can register a mock flow into the registry via `getFlowDefinitionRegistry()`, then trigger the event that enters the subflow. This is appropriate when you only need to verify:

1. The parent flow selects the right subflow.
2. Data is mapped from the parent flow to the subflow.
3. The subflow outcome is received and triggers the transition back in the parent flow.

A real flow with multiple payment branches should test at least **success**, **cancel**, and **error** outcomes per its contract. Tests dedicated to `payment` verify the subflow's internal logic; parent flow tests focus on orchestration between flows.

If you only call `setCurrentState("review")` and skip actually triggering the subflow, you have not proven input mapping, output mapping, or exception paths of the subflow call.

## 9. Organizing the Test Contract by Behavior

A useful test suite does more than check the starting state. It should express **every important event and business branch**:

| Test group | Sample scenario | Expected assertion |
| --- | --- | --- |
| Start | Start flow without input | First state and execution active |
| Input | Start with `customerId` | Data transferred to the appropriate scope or service |
| Forward transition | `continue` | Moves to next state |
| Backward transition | `back` | Returns to previous state; required data preserved |
| Successful completion | `submit` | Execution ended, correct outcome |
| Cancellation | `cancel` | Execution ended, cancel outcome |
| Binding | Submit valid/invalid field | Model has right value or binding error |
| Validation | Form missing required field | Stays in current state, displays error, does not call success action |
| Action/service | Event invokes service | Stub called properly and result stored in scope |
| Subflow | Success/failure/cancel | Parent handles outcome properly |
| Exception/recovery | Service raises error | Flow follows exception handler or application returns error as designed |

Name tests after **the event and expectation**, such as `testInvalidEmailStaysAtContact`, rather than one long method traversing the whole journey with assertions only at the end. Full end-to-end journey tests are still needed because they catch initialization, binding, and scope-transfer bugs that "jumping straight" via `setCurrentState` can miss.

For validation, asserting only `assertCurrentStateEquals("contact")` is insufficient if other causes could also keep the state unchanged. Also verify that the error was recorded properly and the business service did not run, depending on how the model and message context are configured.

## 10. Boundaries of AbstractXmlFlowExecutionTests

This class tests **flow execution** at the engine layer, along with dependencies mocked or configured for the flow builder. It does not by itself guarantee:

- Flow URLs are mapped properly in `DispatcherServlet` via `FlowHandlerMapping`.
- `FlowHandlerAdapter`, Servlet sessions, and persistence repositories behave like production in the deployed environment.
- JSP/Thymeleaf renders HTML, CSRF tokens are submitted, or Ajax JavaScript updates fragments properly.
- Session cookies, redirects, browser back/refresh, or expired execution keys are handled across the full HTTP stack.

Therefore, divide responsibilities as follows:

```mermaid
flowchart LR
    A["Unit test: service/validator"] --> B["Flow test: AbstractXmlFlowExecutionTests"]
    B --> C["Spring MVC integration test"]
    C --> D["Browser / end-to-end test"]
```

**Flow tests** catch bugs in XML configuration, state/event/transition setup, and orchestration logic. **MVC integration tests** verify handler mapping/adapter, security filters, and how HTTP requests are translated into an external context. **Browser/E2E tests** verify pages, cookies, execution URLs, redirects, and real Ajax behavior.

A test in `AbstractXmlFlowExecutionTests` can run completely with mock services. If the goal is to verify database transactions or real session state, add tests using the appropriate infrastructure. Do not treat passing engine-layer tests as proof that the system is tested from UI to storage.

## 11. Common Errors and Troubleshooting Checklist

| Symptom | Common cause | Check |
| --- | --- | --- |
| `getResource(...)` cannot find file | XML not in matching package or wrong relative path | Check `src/test/resources` and test classpath |
| Tests not discovered by runner | Runner only runs Jupiter while class extends `TestCase` | Enable JUnit 3-compatible runner/engine, check `test...` names |
| Opening flow fails on expression | Service bean in XML is not registered | Override `configureFlowBuilderContext(...)` and register exact name |
| `setEventId("continue")` does not change state | Event doesn't match `on`, `resumeFlow` not called, or blocked by validation | Check XML, binding, and current event |
| `assertFlowExecutionOutcomeEquals(...)` fails | Outcome differs from end-state ID or flow hasn't ended | Check `assertFlowExecutionEnded()` and target transition |
| Test from `setCurrentState(...)` passes but real path fails | Skipped `on-start`, input, or earlier state's action | Add `startFlow(...)` test and traverse full journey |
| Added request parameter but model didn't change | View-state missing `model`/binding or field name mismatch | Check flow model, property name, and converter |
| Subflow test reports flow not found | Test registry lacks the target definition | Register a mock subflow or build the corresponding registry |
| Validation behaves differently from production | Validator/conversion services in mock builder differ from runtime | Configure needed services in test builder and add integration test |
| Test affected by state from prior test | Shared mutable stub/static data or execution not recreated | Keep tests independent, create stubs and contexts per scenario |

When investigating failures, follow the order **test discovery → XML resource → builder dependencies → startFlow → event/resumeFlow → assertions**. This sequence helps distinguish test configuration errors, flow definition errors, and business behavior bugs.

## 12. Hands-On Exercise

Add an `applyCoupon` branch to `checkout`:

1. From `cart`, the `applyCoupon` event calls `couponService.validate(code)`. If valid, store the discount in `flowScope` and keep the user in `cart`; if invalid, display an error without ending the flow.
2. Use `configureFlowBuilderContext(...)` to register a `couponService` stub with predictable results.
3. Write `testValidCouponKeepsCartAndSetsDiscount` and `testInvalidCouponKeepsCartAndReportsError`, passing the `code` request parameter via `MockExternalContext`.
4. Keep the `continue`, `back`, `submit`, and `cancel` tests to catch regressions when adding the new branch.
5. Write at least one test going from `cart` to `completed` after applying a valid code; verify the service is not called more times than expected.

**Completion criteria:** every branch of the flow has a triggering event and a clear expectation on state, scope, outcome, and service interactions. Tests that start directly at a state are complemented by tests that execute from the real start point.

## 13. Key Takeaways

- `AbstractXmlFlowExecutionTests` is the XML flow test class following the `junit.framework.TestCase` inheritance contract.
- `getResource(FlowDefinitionResourceFactory)` is the required hook to specify the **exact XML resource** under test.
- `configureFlowBuilderContext(...)` registers stub/mock services; `getModelResources(...)` supplies model resources from parent flows.
- `startFlow(...)` and `resumeFlow(...)` simulate a flow run and events; `MockExternalContext.setEventId(...)` attaches the event name to the simulated request.
- `assertCurrentStateEquals(...)`, `assertFlowExecutionActive()`, `assertFlowExecutionEnded()`, and `assertFlowExecutionOutcomeEquals(...)` verify actual behavior.
- `setCurrentState(...)` is convenient for testing isolated branches, but full paths must still be tested via real startup.
- Servlet concerns, MVC mapping/adapter, rendering, security, sessions, and Ajax require additional integration tests at the appropriate layer.

### Official References

- [Spring Web Flow Reference Guide – Testing Flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#testing-flows): declaring subclasses, flow resources, mock beans, startup, events, subflows.
- [Javadoc AbstractXmlFlowExecutionTests](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html): constructors, hooks, and superclasses for XML tests.
- [Javadoc AbstractFlowExecutionTests](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html): start/resume, assertions, scopes, and lifecycle.
- [Javadoc AbstractExternalizedFlowExecutionTests](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractExternalizedFlowExecutionTests.html): bean registration hooks, resource/model/subflow registry.
- [Javadoc MockExternalContext](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/MockExternalContext.html): events, request parameters, user, session, and Ajax flag.
