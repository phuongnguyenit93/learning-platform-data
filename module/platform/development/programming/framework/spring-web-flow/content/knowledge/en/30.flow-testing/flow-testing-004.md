# Registering Mock Services with MockFlowBuilderContext in Spring Web Flow Tests

In a registration, checkout, or application review flow, navigation logic does not depend solely on events sent by the user. A `decision-state` may call `eligibilityService.isEligible()`, an `action-state` may call `orderService.save(...)`, or a flow initialization action may load a draft from the database. During flow testing, having to start a database, email system, and HTTP server just to verify one transition makes the test suite slow, hard to reproduce, and difficult to drive through rare outcomes like business rejections.

**Spring Web Flow (SWF)** provides `MockFlowBuilderContext` to support **building flow definitions in tests**. Through this context, a test can register mock/fake beans referenced by expressions in the flow XML. You actively control service outcomes, fire events, and verify the flow's state or outcome without running all of Spring MVC.

This lesson belongs to the **Flow Testing** chapter of the `SPRING_WEB_FLOW` module. The focus is on using `MockFlowBuilderContext.registerBean(...)` inside `configureFlowBuilderContext(...)`, distinguishing fake services from the mock context, writing extensible XML test examples, designing tests for success/failure/cancellation/retry, and identifying the boundaries of this test style regarding form binding, validation, sessions, Spring Security, and HTTP integration.

## 1. What Problem Does MockFlowBuilderContext Solve?

An XML flow can reference Spring beans via expressions:

~~~xml
<decision-state id="checkEligibility">
    <if test="eligibilityService.isEligible()"
        then="approved"
        else="rejected" />
</decision-state>
~~~

In the real application, `eligibilityService` might call a database or external API. In a **flow execution test**, we do not want this call going out to real systems. Instead, register a fake object with the same bean name and required methods:

~~~java
@Override
protected void configureFlowBuilderContext(
        MockFlowBuilderContext builderContext) {
    builderContext.registerBean("eligibilityService", fakeEligibilityService);
}
~~~

When the flow definition is built, the builder resolves the `eligibilityService` bean from the test context. When the test triggers an event entering `checkEligibility`, the expression invokes the fake service. The `true` or `false` value returned by the fake determines which branch the flow takes.

Separate three responsibilities:

| Artifact | Role | Does NOT do |
|---|---|---|
| **`MockFlowBuilderContext`** | Provides beans/conditions for building the flow definition in tests | Does not auto-generate fake responses for every service |
| **Fake/stub/mock service** | Returns test-controlled results; can record call counts | Does not build flow XML or select transitions |
| **`AbstractXmlFlowExecutionTests`** | Loads flow definitions, starts executions, fires events, and asserts states/outcomes | Does not test URL mappings, security filters, or real JSPs |

**Key point:** `MockFlowBuilderContext` is not a production replacement for `FlowExecutor`, nor does it automatically mock every dependency of the flow. The test itself must create the fake object, register it **before the flow definition is used**, and verify the outcome.

### 1.1. Flow of a Test Case

~~~mermaid
flowchart TD
    T["Flow execution test"] --> R["getResource: select flow XML"]
    R --> C["configureFlowBuilderContext"]
    C --> B["registerBean: eligibilityService = fake"]
    B --> D["Build flow definition"]
    D --> S["startFlow: review"]
    S --> E["signalEvent: submit"]
    E --> F["decision-state calls fake.isEligible"]
    F -->|"true"| A["end-state: approved"]
    F -->|"false"| N["view-state: rejected"]
    A --> K["Assert outcome and call count"]
    N --> K
~~~

This diagram illustrates the testing concept, not every internal SWF class. Exact hook ordering and lifecycle depend on the test support version, but dependencies must be ready when the builder resolves them.

## 2. Designing a Small Flow for Testing

Suppose the user is on the `review` page and clicks `submit`. The flow asks a service whether the user is eligible:

- **Eligible:** the flow ends with outcome `approved`.
- **Ineligible:** displays the `rejected` page, allowing the user to go back and try again later or cancel.
- **Cancel:** ends with outcome `cancelled` without calling the eligibility service.

Sample files are located at:

~~~text
src/
  test/
    java/com/example/flow/FakeEligibilityService.java
    java/com/example/flow/EligibilityFlowExecutionTests.java
    resources/flows/eligibility/eligibility-flow.xml
~~~

This is an **example** structure and does not require changing your existing module layout. The test will point directly to the XML resource in the test directory.

### 2.1. Minimal XML Definition

~~~xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd">

    <view-state id="review" view="review">
        <transition on="submit" to="checkEligibility"
                    bind="false" validate="false" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <decision-state id="checkEligibility">
        <if test="eligibilityService.isEligible()"
            then="approved"
            else="rejected" />
    </decision-state>

    <view-state id="rejected" view="rejected">
        <transition on="retry" to="review"
                    bind="false" validate="false" />
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false" />
    </view-state>

    <end-state id="approved" />
    <end-state id="cancelled" />
</flow>
~~~

Because the goal here is **testing dependencies and navigation**, the flow has no form model and performs no binding/validation. Therefore, we intentionally set `bind="false" validate="false"` on events. Form/validation features must be tested separately on a flow with a real model.

A `decision-state` evaluates its condition automatically when entered; the test **does not send** `true` or `false` events. The `then` and `else` attributes point to state IDs, not URLs or bean names.

### 2.2. Business Rules Under Test

| Current state | Event / result | Next state or outcome | Service called? |
|---|---|---|---|
| `review` | `submit`, fake returns `true` | `approved` (flow ends) | Yes, once |
| `review` | `submit`, fake returns `false` | `rejected` | Yes, once |
| `review` | `cancel` | `cancelled` (flow ends) | No |
| `rejected` | `retry` | `review` | Not called again during retry step |
| `rejected` | `cancel` | `cancelled` | No additional call |
| `review` after retry | Second `submit` | Based on fake's value on second check | Yes, once more |

This table serves as the behavioral contract for writing tests. It does not use HTTP status `200` or HTML content to infer the flow went the right way; tests must verify the **current state or end-state outcome**.

## 3. Writing a Controllable Fake Service

A fake service does not necessarily require Mockito. A small Java class is often sufficient for a boolean decision:

~~~java
package com.example.flow;

public class FakeEligibilityService {

    private boolean eligible;
    private int invocationCount;

    public void setEligible(boolean eligible) {
        this.eligible = eligible;
    }

    public boolean isEligible() {
        invocationCount++;
        return eligible;
    }

    public int getInvocationCount() {
        return invocationCount;
    }

    public void reset() {
        eligible = false;
        invocationCount = 0;
    }
}
~~~

The fake provides two capabilities:

1. **Outcome control:** call `setEligible(true/false)` to force the flow down the desired branch.
2. **Interaction observation:** check `getInvocationCount()` to verify the flow calls the service the right number of times.

Do not place the fake into `flowScope`. It is a dependency that the flow definition resolves from the builder context; whereas `flowScope` stores **data for a running flow session**, such as an order draft. The two concepts are not interchangeable.

### 3.1. How Do Fakes, Stubs, and Mocks Differ?

These terms are often used with slight overlap:

| Test double type | Example | When appropriate |
|---|---|---|
| **Stub** | `isEligible()` always returns `true` | Only testing a simple branch |
| **Fake** | Has an `eligible` field, counter, and minor internal logic | Testing multiple scenarios in the same test class |
| **Library mock** | Mockito `when(...).thenReturn(...)` and `verify(...)` | Need detailed interaction setup and call assertions |

`MockFlowBuilderContext` is a **test context**, not a requirement that registered beans be created by Mockito. It accepts a hand-written fake, a Mockito mock, an in-memory implementation, or a simple stub as long as the object exposes the API expected by the flow's expressions.

## 4. Registering the Fake via configureFlowBuilderContext

With traditional Spring Web Flow 2.x test support, an XML test usually extends `AbstractXmlFlowExecutionTests`. Two key hooks:

- `getResource(FlowDefinitionResourceFactory)`: specifies the XML file to build.
- `configureFlowBuilderContext(MockFlowBuilderContext)`: registers beans referenced by the XML during flow building/execution.

The Java example uses **`test...` test methods** compatible with JUnit 3-based test support in certain SWF 2.x versions. In projects using JUnit 4/5, select a compatible runner/adapter or adapt the test structure to the active API; do not simply attach `@Test` and assume all lifecycle hooks are invoked identically.

~~~java
package com.example.flow;

import org.springframework.webflow.engine.builder.FlowDefinitionResource;
import org.springframework.webflow.engine.builder.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockFlowBuilderContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class EligibilityFlowExecutionTests
        extends AbstractXmlFlowExecutionTests {

    private final FakeEligibilityService fakeEligibilityService =
        new FakeEligibilityService();

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createFileResource(
            "src/test/resources/flows/eligibility/eligibility-flow.xml");
    }

    @Override
    protected void configureFlowBuilderContext(
            MockFlowBuilderContext builderContext) {
        builderContext.registerBean(
            "eligibilityService", fakeEligibilityService);
    }

    public void testEligibleApplicantIsApproved() {
        fakeEligibilityService.setEligible(true);

        startFlow();
        assertCurrentStateEquals("review");

        signalEvent("submit");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("approved");
        assertEquals(1, fakeEligibilityService.getInvocationCount());
    }

    public void testIneligibleApplicantSeesRejected() {
        fakeEligibilityService.setEligible(false);

        startFlow();
        signalEvent("submit");

        assertCurrentStateEquals("rejected");
        assertEquals(1, fakeEligibilityService.getInvocationCount());
    }

    public void testCancelNeverInvokesService() {
        startFlow();
        signalEvent("cancel");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("cancelled");
        assertEquals(0, fakeEligibilityService.getInvocationCount());
    }

    public void testRetryEvaluatesAgain() {
        fakeEligibilityService.setEligible(false);
        startFlow();

        signalEvent("submit");
        assertCurrentStateEquals("rejected");

        fakeEligibilityService.setEligible(true);
        signalEvent("retry");
        assertCurrentStateEquals("review");

        signalEvent("submit");
        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("approved");
        assertEquals(2, fakeEligibilityService.getInvocationCount());
    }
}
~~~

**How to read the test:**

1. The `fakeEligibilityService` field is created by the test, not a production bean.
2. `getResource(...)` selects the XML flow under test; the path must exist relative to how the runner executes. If the application uses classpath resources, adjust the factory method and resource path for the active version's API.
3. `configureFlowBuilderContext(...)` calls `registerBean("eligibilityService", fakeEligibilityService)`. This string name **must match** `eligibilityService` in XML exactly.
4. `startFlow()` starts an execution of the built flow; the initial state is `review`.
5. `signalEvent("submit")` simulates the user firing an event from the view, moving to the decision-state.
6. Assertions verify the state/outcome and how many times the fake was invoked, catching both navigation bugs and missing dependency calls.

Classes and imports in this example follow the SWF 2.x test support line. For other Spring Web Flow versions, verify packages, hook signatures, resource factories, and JUnit integration in your active dependencies; this is a **technical illustration pattern**, not a guarantee to compile across every Spring Framework/Jakarta generation.

### 4.1. Why Must Registration Happen Before startFlow?

Flow definitions contain expressions referencing bean names. If you modify objects in the builder context after `startFlow()` or the build step has already run, those changes may not be used to resolve dependencies as expected.

Therefore, place registration inside `configureFlowBuilderContext(...)`, not at the end of a test after `startFlow()`. To change **outcomes** within the same test, mutate a field on the already-registered fake; to swap the **bean implementation**, rebuild the flow/context using the test support's mechanism.

### 4.2. Do Not Share a Stateful Fake That Leaks Across Tests

Because the fake has `invocationCount`, sharing one instance across multiple tests without resetting makes call-count assertions depend on test execution order.

Ways to manage this:

- Create a **new test fixture instance** per test, as in standard JUnit 3 lifecycles.
- If using JUnit 5 with `@TestInstance(PER_CLASS)` or a custom runner that reuses objects, call `reset()` in an appropriate hook before each test.
- Never register a static singleton fake across parallel tests unless race conditions and data isolation are handled.
- With Mockito, create a fresh mock per test or reset under a clear policy to avoid accidental stub reuse.

In the example above, tests use per-instance state. If a project changes test runners, re-verify this assumption.

## 5. Testing Branches, Termination, and Retries

### 5.1. The then Branch: Service Returns true

Expected path:

~~~text
review --(submit)--> checkEligibility
                       isEligible() == true
                           |
                           v
                       approved [end-state]
~~~

`testEligibleApplicantIsApproved` checks three things:

- The fake returns `true`, so `decision-state` picks `then="approved"`.
- The flow actually **ends**, rather than merely rendering a view with that name.
- The service is called once upon entering the decision-state.

Asserting only `assertFlowExecutionEnded()` is insufficient: a bug could mistakenly end at `cancelled`. Therefore, also assert the **outcome ID**.

### 5.2. The else Branch: Service Returns false

Expected path:

~~~text
review --(submit)--> checkEligibility
                       isEligible() == false
                           |
                           v
                       rejected [view-state]
~~~

Here the flow **has not ended** because `rejected` is a `view-state`; the user can fire `retry` or `cancel`. Thus the test asserts `assertCurrentStateEquals("rejected")`, not that execution has ended.

### 5.3. Cancellation Must Not Invoke the Service

A common mistake when structuring flows is placing the eligibility check in a hook that runs immediately on view entry; then even cancelling accidentally calls the service. With the sample XML, the `cancel` event goes straight to `end-state cancelled`, so the fake has a count of `0`.

Tests should verify **what must not happen**, not just what must happen: `cancel` does not trigger eligibility checks, create transactions, send emails, or perform writes.

### 5.4. Does Retry Call the Service a Second Time?

In the XML, `retry` only transitions back to `review`. Only the second submit enters `checkEligibility` again. A test can flip the fake from `false` to `true` between the two submits to prove both the retry path and the subsequent evaluation.

This is a simple example of testing a **flow across multiple events**, rather than a single isolated transition.

## 6. Registering Multiple Fake Services

Real flows often use multiple dependencies. For example:

~~~xml
<on-start>
    <evaluate expression="draftService.load()" result="flowScope.draft" />
</on-start>

<action-state id="submitOrder">
    <evaluate expression="orderAction.execute(flowRequestContext)" />
    <transition on="success" to="completed" />
    <transition on="invalid" to="review" />
</action-state>
~~~

The test can then register multiple beans:

~~~java
@Override
protected void configureFlowBuilderContext(
        MockFlowBuilderContext builderContext) {
    builderContext.registerBean("draftService", fakeDraftService);
    builderContext.registerBean("orderAction", fakeOrderAction);
}
~~~

**Note:** this is only a dependency configuration snippet for a **different flow**; do not insert it into the `eligibility` flow from earlier. `fakeDraftService` and `fakeOrderAction` must be instantiated in the test fixture with matching methods. `orderAction` can be the real action backed by a fake repository/service, or a fake action returning an `Event` per contract.

If you want tests not to skip important logic in a Java action, instead of mocking `orderAction` itself, let the **real action** run with a **fake service** injected via constructor; this verifies both the action's outcome handling and the flow's transitions. Faking only external dependencies like databases/email/APIs is usually more valuable.

### 6.1. Example: Real Action Calling a Fake Service

~~~java
public final class SubmitOrderAction implements Action {

    private final OrderService orderService;

    public SubmitOrderAction(OrderService orderService) {
        this.orderService = orderService;
    }

    @Override
    public Event execute(RequestContext context) {
        OrderDraft draft =
            (OrderDraft) context.getFlowScope().get("draft");

        SaveResult result = orderService.save(draft);

        if (result == SaveResult.SAVED) {
            return new Event(this, "success");
        }
        return new Event(this, "invalid");
    }
}
~~~

`OrderService`, `OrderDraft`, and `SaveResult` are application-defined types; import `Action`, `Event`, and `RequestContext` from SWF. The test's fake service can return `SAVED` or `INVALID` to exercise the real action. An exception from the service **does not automatically turn into an `invalid` event**; if an error execution branch is needed, the action/service must explicitly design exception handling.

## 7. Mockito Is Optional, Not Required

If the project already uses Mockito, tests can create a service interface mock and register it with the same mechanism:

~~~java
private final EligibilityService eligibilityService =
    Mockito.mock(EligibilityService.class);

@Override
protected void configureFlowBuilderContext(
        MockFlowBuilderContext builderContext) {
    builderContext.registerBean("eligibilityService", eligibilityService);
}

public void testApprovedWithMockito() {
    Mockito.when(eligibilityService.isEligible()).thenReturn(true);

    startFlow();
    signalEvent("submit");

    assertFlowExecutionOutcomeEquals("approved");
    Mockito.verify(eligibilityService, Mockito.times(1)).isEligible();
}
~~~

Here `EligibilityService` is an application-declared interface with `boolean isEligible()`; matching Mockito dependencies and imports are required. Spring Boot's `@MockBean` is not needed if the flow test does not start a Boot context. `registerBean(...)` accepts the **object instance** created by Mockito and supplies it during flow building/execution.

**When to choose which?** A hand-written fake is helpful when simulating state changes across events (`retry`), whereas Mockito is convenient when you want to `verify` methods, arguments, call counts, or stubbed return sequences. Neither option is inherently superior in every situation.

## 8. Limitations of MockFlowBuilderContext

A green test with a fake service proves **flow-level navigation logic** under the configured test conditions. It does not prove the entire web application works properly.

| What to test | Does MockFlowBuilderContext cover it alone? | Additional test type |
|---|---|---|
| Bean name resolved by flow XML | Yes, if `registerBean` matches | XML flow test |
| `then`/`else` based on fake result | Yes | Flow execution test |
| `retry`, `cancel` events, and end-states | Yes | Flow execution test |
| Java action combined with fake service | Yes, when test registers proper action | Flow test + action unit test |
| `FlowHandlerMapping` selection for real URLs | No | Spring MVC integration test |
| `DispatcherServlet`, `FlowHandlerAdapter` | No | Web/MVC integration test |
| Proper HTML/JSP/Thymeleaf rendering | No | View/integration test |
| CSRF and Spring Security filter chain | No | Spring Security Test / MockMvc |
| Form binding and validation | Only within scope of configured model/validator | Flow test + binding/validation integration |
| JPA transactions, optimistic locking, rollback | No | Service/repository integration test |
| Session timeout and repository snapshots | Not completely | FlowExecutor/repository + HTTP integration |
| Real API calls or email sending | No (replaced by fakes) | Purpose-built contract/integration test |

For a form wizard, flow tests may need to mock `RequestContext`/`ExternalContext`, input attributes, and matching validators to simulate binding. Do not assume that because you used `MockFlowBuilderContext`, all runtime dependencies are automatically mocked or every controller bug has been tested.

### 8.1. How Does It Differ from Spring's ApplicationContext?

- **A real ApplicationContext** manages production beans, scopes, post-processors, injection, transaction proxies, and other runtime configurations.
- **MockFlowBuilderContext** is a helper context for the **flow builder during testing**, providing required beans and flow components in a lightweight manner.

If the flow relies on AOP proxies, method security, or `@Transactional`, a fake instantiated with `new` and passed to `registerBean` **does not receive those production interceptors** automatically. Tests requiring real transaction/authorization enforcement must run at the integration layer with the appropriate context.

### 8.2. How Does It Differ from MockMvc?

`MockMvc` simulates requests through Spring MVC, capable of testing handler mappings, configured filter chains, HTTP results, and views. `AbstractXmlFlowExecutionTests` focuses on the **flow execution model**: starting the flow, firing events, and verifying states and outcomes.

Both test types complement each other: a flow unit test for business decisions, and a web integration test for how the browser starts/resumes a flow via execution URLs and sessions.

## 9. Common Errors When Calling registerBean

| Symptom | Possible cause | How to check |
|---|---|---|
| Bean `eligibilityService` not found | Bean name in XML differs from `registerBean` | Compare names and case sensitivity |
| Expression cannot invoke method | Fake missing public method or incompatible signature | Check `isEligible()` and return type |
| Flow misses expected branch | Fake returns wrong value or test fires wrong event | Assert initial state, outcome, and call counts |
| Test hits unintended handler | Built wrong flow XML | Check `getResource(...)` and fixture path |
| Test passes sometimes, fails sometimes | Fake state shared across tests | Create a fresh fixture or reset before each test |
| Test edits fake after flow is built | Trying to swap bean instead of mutating bean state | Register beforehand; mutate fake field or rebuild flow |
| Cancel test still calls service | Service called in startup/view hook instead of decision-state | Inspect action placement and transition paths |
| Tested `approved` branch but forgot `rejected` | Missing branch coverage | Drive fake to return both true and false |
| Exception mistaken for `else` | Fake/service throws inside `test` expression | Check error handling; `else` only matches false |
| XML flow test green but real POST fails | Execution URL, CSRF, view/validator untested | Add MVC + Security integration tests |
| Service retains state from prior case | Shared test instance/static fake | Isolate fixtures, reset, and check parallel execution |

## 10. Designing Tests for Exceptions and Abnormal Outcomes

Instead of returning true/false, a service might throw an exception when unable to reach the database. This is **different** from the business decision "not eligible."

You can extend the fake:

~~~java
public boolean isEligible() {
    invocationCount++;

    if (simulateOutage) {
        throw new IllegalStateException("Service temporarily unavailable");
    }

    return eligible;
}
~~~

The `simulateOutage` field must be declared and configurable in the fake when applying this extension. When an exception is thrown inside a `decision-state`, SWF does not automatically follow `else="rejected"`. Error tests must assert the appropriate exception-handling mechanism (if the flow defines a recovery path) or verify that the failure surfaces as an execution error.

For critical business logic, design meaningful outcomes such as `APPROVED`, `REJECTED`, `PENDING`, and `TEMPORARY_ERROR` instead of collapsing everything into a Boolean. An action-state can translate service responses into explicit events, and the fake can trigger each outcome one by one.

### 10.1. Also Testing That No Writes Occur

If an order action calls a fake repository/service, in addition to asserting the `completed` outcome, verify:

- On `cancel`, `save` invocation count is **0**.
- On `invalid` outcome, no record is created.
- On `success` outcome, the action calls the service exactly once.
- On retry, data is not written twice if an earlier attempt already succeeded; the service must implement duplicate/idempotency checks if required by business rules.
- On expired sessions or invalid execution keys, never automatically retry a mutating POST transaction.

These assertions are especially important because navigation tests **cannot replace** verifying business side effects inside services.

## 11. Practice Exercise: Replacing a Real Service with a Fake

Design a scholarship application review flow:

1. `view-state submitApplication` fires event `next`.
2. `decision-state eligibilityCheck` calls bean `scholarshipPolicyService.isEligible()`.
3. On `true`, transition to `reviewOffer`; on `false`, transition to `notEligible`.
4. From `reviewOffer`, the user can `accept` to end at `accepted` or `cancel` to end at `cancelled`.
5. From `notEligible`, the user can `back` to return or `cancel`.

Test requirements:

- Put the XML in test resources and create a class extending `AbstractXmlFlowExecutionTests`.
- Inside `configureFlowBuilderContext(MockFlowBuilderContext)`, register the fake under bean name `scholarshipPolicyService`.
- Have the fake return `true` and assert state `reviewOffer`.
- Have the fake return `false` and assert state `notEligible`.
- Send event `cancel` from the initial state and verify the fake was not called.
- After a `false` run, flip the result to `true`, fire `back` then `next`, and verify the second invocation.
- Intentionally register the wrong bean name in a separate test and observe the dependency resolution error.
- Add a fake service mode that throws an exception and distinguish this error from a Boolean `false` result.

**Completion criteria:** the learner can clearly explain where the fake bean is created, when it is registered in `MockFlowBuilderContext`, which name the XML flow uses to reference it, how an event triggers the service call, which states/outcomes must appear, and the test's limits in proving HTTP/Spring MVC/Spring Security/transaction behavior.

## 12. Checklist for a Reliable Flow Test

- [ ] Flow XML is loaded from the right fixture resource.
- [ ] Bean name in `registerBean(...)` matches the XML expression.
- [ ] Fake/mock exposes public methods and compatible return types.
- [ ] Dependencies are registered before the flow is built/executed.
- [ ] Each test controls the initial state of the fake.
- [ ] Assert the **initial state** before firing events.
- [ ] Assert the **exact state or outcome**, not merely "no exception."
- [ ] Include tests for `true`, `false`, `cancel`, and `retry` branches.
- [ ] Include assertions on service call counts or side effects.
- [ ] Test exceptions separately from negative business results.
- [ ] Do not use this unit-level test result to claim Spring MVC, sessions, CSRF, or the DB have been tested.
- [ ] Supplement with integration tests for boundaries outside the builder context.

**Conclusion:** `MockFlowBuilderContext` is the bridge between a flow definition and fake dependencies in tests. By registering the right bean names and actively controlling service outcomes, you can verify events, transitions, decision-states, end-states, and retry paths quickly and repeatably. Keep boundaries clear: fakes serve flow testing; transactional integrity, security, and web integration must be verified at their respective test layers.
