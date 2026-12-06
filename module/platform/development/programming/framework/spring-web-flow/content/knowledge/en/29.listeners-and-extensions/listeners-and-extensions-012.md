# Testing Extensions Using Contracts and Failure Scenarios

## 1. Objectives and Context

A listener recording state transitions may work fine in a demo yet fail when a user resubmits a form, a subflow ends, or the metrics backend experiences an outage. An authorization extension may pass unit tests yet never actually be registered with the flow executor serving HTTP traffic. Therefore, testing extensions must prove both the extension's isolated behavior and how it participates in a multi-step journey.

In the **SPRING_WEB_FLOW** module, this lesson focuses on extensions tied to Spring Web Flow's states, events, transitions, and subflows. The running example is an application submission journey: `details → review → submit → done`, with back navigation and recovery when a service is temporarily unavailable. Spring MVC accepts requests; Web Flow orchestrates navigation; listeners support observation or enforce a clearly defined cross-cutting policy.

After this lesson, you will be able to:

- Write contracts specifying inputs, observable outcomes, and forbidden side effects.
- Pick the right test layer for listeners, actions, validators, converters, and registration config.
- Verify technical failures, retries, and scope lifecycles with repeatable scenarios.
- Distinguish terminating a flow session, completing a business operation, and committing data.
- Identify which parts need the real flow engine, real repository, or HTTP integration.

API examples in this lesson anchor on **Spring Web Flow 3.0.0** for concrete signatures; this is not a claim about the latest version. Test examples use the `junit.framework.TestCase` style of the flow test support classes; if a project runs only JUnit Platform, configure support for running those tests. Code snippets are practice material for a test project and do not themselves generate source files inside the lesson module.

## 2. What Makes Up an Extension's Contract?

A contract is a statement of behavior that consumers are entitled to rely on. It must be more specific than "the listener works properly." A useful contract includes:

| Element | Question to Answer | Example |
|---|---|---|
| Preconditions | When is the extension called and what data already exists? | Target state entered; an active flow exists |
| Inputs | What data is read and how are missing values handled? | Uses only flow ID and state ID |
| Outcomes | What can be verified after the call? | Sink receives one state-entry record |
| Side effects | What is allowed to change? | Emits telemetry; does not alter form or outcome |
| Error policy | Which errors are absorbed and which must fail the operation? | Telemetry sink outage does not block navigation |
| Lifecycle | Is transient state request-, flow-, or application-scoped? | Never retains `RequestContext` in a singleton |
| Repeat & concurrency | Are repeated calls or concurrent executions safe? | No shared `currentUser` field |
| Observability | Where is evidence of errors and recovery recorded? | Dropped-sample counter, business error code |

Do not apply a single error policy to every kind of extension. Non-critical telemetry can usually degrade gracefully. Authorization checks or mandatory business audits may need to reject operations. In the latter case, the contract must specify which side effects are blocked before rejection and what result is returned to the user.

### 2.1. Example Contract for an Observation Listener

Name the contract `STATE_TELEMETRY_V1`:

1. Each time the engine notifies that a state was entered, the listener sends exactly one sample to the sink during that callback.
2. The sample contains only flow and state identifiers—no form data or request parameters.
3. The listener does not mutate scopes, emit extra events, or hijack navigation.
4. When the sink throws `TelemetryUnavailableException`, the listener increments a dropped-sample counter and returns normally.
5. Other programming bugs are not caught indiscriminately and ignored.

"Exactly one sample per callback" does not mean one sample per business action. Returning to a state creates another state-entry event. Counting how many applications were genuinely created requires evidence from the business service or committed data.

### 2.2. Example Contract for an Authorization Extension

For an extension guarding access to the confirmation step:

- Unauthorized users must never reach the application submission service.
- Denials translate to a page or message per application policy.
- Forms containing personal data are never logged in denial logs.
- Permission changes between two requests are handled per the chosen policy, rather than trusting a stale permission flag stored indefinitely in flow scope.

Tests must include both positive and negative assertions: a denial result **and** zero calls to the service.

## 3. Understand Callback Boundaries Before Writing Assertions

`stateEntering` is the point before entering a state, whereas `stateEntered` is the notification after transitioning into the state. `exceptionThrown` notifies of an error before the flow's handlers process it; observing an error does not prove the overall request failed. `sessionEnded` is also called when a subflow session ends, so not every call indicates completion of the entire journey. These boundaries are documented in the [FlowExecutionListener 3.0.0 Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/execution/FlowExecutionListener.html).

Implications for test design:

- Use the ending callback's `session` parameter to identify which session ended; do not infer it from an active session that may have changed.
- When testing recoverable errors, assertions must include the final state and data preserved for recovery.
- A request-completed callback is not proof that a database transaction committed or an external system received a message.
- If ordering between two extensions is a business requirement, test the real configuration and the resulting behavior of that order.

Never snapshot the entire callback list just to lock down implementation details. Assert milestones meaningful to the contract—for example, that authorization runs before a persistence call. Only assert full ordering when the full sequence itself is a committed behavior.

## 4. Choosing Test Layers by Required Evidence

| Layer | What Is Used? | What It Proves | What It Does Not Prove |
|---|---|---|---|
| Unit | Call extension directly with test doubles | Data mapping, error policy, no scope mutation | Whether the engine actually calls it |
| Flow integration | Flow XML and real engine, stubbed services | Events lead to right states; listener runs in flow lifecycle | Production MVC and repository config |
| Configuration integration | Real application context and registry/executor | Bean registered, flow filter right, dependencies wired | Browser behavior |
| Repository integration | Real execution storage and restoration | Pause/resume, serialization if used, expiration and locking | All client-side network scenarios |
| HTTP / end-to-end | MVC, session, forms, and browser or HTTP client | Binding, redirects, execution keys, user-visible outcomes | Every extension error combination |

`MockRequestContext` is useful for invoking actions or listeners in isolation, but it does not run the engine lifecycle on its own. See [MockRequestContext Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/test/MockRequestContext.html). XML flow tests can use `AbstractXmlFlowExecutionTests`, which provides hooks for flow resources and dependencies. See [AbstractXmlFlowExecutionTests Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html).

## 5. Unit Test Example: Telemetry Listener with an Explicit Error Policy

### 5.1. Extension Code

Place illustrative code in package `example.webflow`. `Sink` is an application-defined port, not a built-in Spring Web Flow API.

```java
package example.webflow;

import java.util.concurrent.atomic.AtomicInteger;
import org.springframework.webflow.definition.StateDefinition;
import org.springframework.webflow.execution.FlowExecutionListener;
import org.springframework.webflow.execution.RequestContext;

public final class StateTelemetryListener implements FlowExecutionListener {
    public interface Sink {
        void record(String flowId, String stateId);
    }

    public static final class TelemetryUnavailableException
            extends RuntimeException {
        public TelemetryUnavailableException(String message) {
            super(message);
        }
    }

    private final Sink sink;
    private final AtomicInteger droppedSamples = new AtomicInteger();

    public StateTelemetryListener(Sink sink) {
        this.sink = sink;
    }

    @Override
    public void stateEntered(RequestContext context,
                             StateDefinition previousState,
                             StateDefinition state) {
        try {
            sink.record(context.getActiveFlow().getId(), state.getId());
        } catch (TelemetryUnavailableException ex) {
            droppedSamples.incrementAndGet();
        }
    }

    public int getDroppedSamples() {
        return droppedSamples.get();
    }
}
```

The sample uses a local counter to illustrate the policy. In a real deployment, export the counter through an appropriate metrics system. `AtomicInteger` protects only the counter; the sink still needs a thread-safety contract for shared use. Never infer that the entire listener is thread-safe merely because it has one atomic field.

Exception catching sits tightly around the sink port and catches only the defined error type. If `record()` returns immediately while dispatching asynchronously, failures occurring afterward must be handled by the async layer; this `catch` block cannot observe them.

### 5.2. Fault-Injectable Test Double

The following fixture is for sequential tests only; its list is not a thread-safe collector.

```java
package example.webflow;

import java.util.ArrayList;
import java.util.List;

public final class RecordingSink implements StateTelemetryListener.Sink {
    public final List<String> samples = new ArrayList<>();
    public boolean unavailable;

    @Override
    public void record(String flowId, String stateId) {
        if (unavailable) {
            throw new StateTelemetryListener.TelemetryUnavailableException(
                "sink temporarily unavailable");
        }
        samples.add(flowId + ":" + stateId);
    }
}
```

### 5.3. Testing the Contract Instead of Just "Does Not Throw"

```java
package example.webflow;

import junit.framework.TestCase;
import org.springframework.webflow.test.MockRequestContext;

public class StateTelemetryListenerTest extends TestCase {
    public void testRecordsStateWithoutChangingFlowData() {
        RecordingSink sink = new RecordingSink();
        StateTelemetryListener listener = new StateTelemetryListener(sink);
        MockRequestContext context = new MockRequestContext();
        context.getFlowScope().put("draftId", "draft-42");

        listener.stateEntered(context, null, context.getCurrentState());

        assertEquals(1, sink.samples.size());
        assertEquals(context.getActiveFlow().getId() + ":"
                + context.getCurrentState().getId(), sink.samples.get(0));
        assertEquals("draft-42", context.getFlowScope().get("draftId"));
        assertEquals(0, listener.getDroppedSamples());
    }

    public void testUnavailableSinkDropsSampleWithoutChangingDraft() {
        RecordingSink sink = new RecordingSink();
        sink.unavailable = true;
        StateTelemetryListener listener = new StateTelemetryListener(sink);
        MockRequestContext context = new MockRequestContext();
        context.getFlowScope().put("draftId", "draft-42");

        listener.stateEntered(context, null, context.getCurrentState());

        assertTrue(sink.samples.isEmpty());
        assertEquals(1, listener.getDroppedSamples());
        assertEquals("draft-42", context.getFlowScope().get("draftId"));
    }
}
```

These tests prove callback handling with a mock context. They do not prove the listener avoids blocking navigation in a real flow. Asserting `draftId` is an example of checking protected data; if the contract protects additional scopes or outputs, include those in the fixture as well.

You can add a test where the sink throws `IllegalArgumentException` to prove programming bugs are not swallowed like transient outage errors. That test should assert the exact exception rather than catching `Exception` and treating any error as passing.

## 6. Testing the Listener with the Real Flow Engine

### 6.1. Minimal Flow for Testing Navigation

Illustrative resource `src/test/resources/flows/review-flow.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="details">

    <view-state id="details">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review">
        <transition on="back" to="details"/>
        <transition on="confirm" to="done"/>
    </view-state>

    <end-state id="done"/>
</flow>
```

This flow deliberately strips out application submission, form binding, and database calls to measure only the listener's effect on navigation. The flow test support sets up a test view environment; this test does not verify that UI templates render properly.

### 6.2. Registering Before Starting the Flow

`setFlowExecutionListener()` attaches the listener to the next execution started in the test class. This is a test-support API, not how production beans are configured. See [AbstractExternalizedFlowExecutionTests](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/test/execution/AbstractExternalizedFlowExecutionTests.html).

```java
package example.webflow;

import org.springframework.webflow.engine.builder.support.FlowDefinitionResource;
import org.springframework.webflow.engine.builder.support.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class ReviewFlowListenerTest extends AbstractXmlFlowExecutionTests {
    private RecordingSink sink;
    private StateTelemetryListener listener;

    @Override
    protected void setUp() throws Exception {
        super.setUp();
        sink = new RecordingSink();
        listener = new StateTelemetryListener(sink);
        setFlowExecutionListener(listener);
    }

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory factory) {
        return factory.createFileResource(
            "src/test/resources/flows/review-flow.xml");
    }

    public void testNextStillWorksWhenTelemetryIsUnavailable() {
        startFlow(new MockExternalContext());
        assertCurrentStateEquals("details");
        int before = listener.getDroppedSamples();

        sink.unavailable = true;
        MockExternalContext request = new MockExternalContext();
        request.setEventId("next");
        resumeFlow(request);

        assertCurrentStateEquals("review");
        assertFlowExecutionActive();
        assertEquals(before + 1, listener.getDroppedSamples());
    }

    public void testReturningToDetailsProducesAnotherEntrySample() {
        startFlow(new MockExternalContext());

        MockExternalContext next = new MockExternalContext();
        next.setEventId("next");
        resumeFlow(next);
        assertCurrentStateEquals("review");

        MockExternalContext back = new MockExternalContext();
        back.setEventId("back");
        resumeFlow(back);
        assertCurrentStateEquals("details");

        long detailEntries = sink.samples.stream()
            .filter(sample -> sample.endsWith(":details"))
            .count();
        assertEquals(2L, detailEntries);
    }

    public void testConfirmEndsFlow() {
        startFlow(new MockExternalContext());
        MockExternalContext next = new MockExternalContext();
        next.setEventId("next");
        resumeFlow(next);
        assertCurrentStateEquals("review");

        MockExternalContext confirm = new MockExternalContext();
        confirm.setEventId("confirm");
        resumeFlow(confirm);

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("done");
    }
}
```

`setEventId()` sets the event on the test mock request. It tests orchestration without simulating submit-button parameter syntax; real HTTP syntax still needs testing at the MVC layer. See [MockExternalContext 3.0.0](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/test/MockExternalContext.html).

Asserting `before + 1` fits this specific fixture: going from `details` to `review` enters one state. If an intermediate `action-state` is added to the flow, revisit the measured contract rather than arbitrarily adjusting counts to keep the test green.

### 6.3. Avoid Skipping the Very Lifecycle Under Test

`setCurrentState()` is handy for isolating a single transition. However, using it to jump straight to `review` can bypass startup listeners, input mapping, or data created in earlier steps. To test a listener's journey, start the flow and send events through the relevant steps. Flow test support documents starting, resuming, and state assertions in [AbstractFlowExecutionTests](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html).

## 7. Failure Matrix: Every Error Needs an Observable Outcome

The table below is a test specification for the application-submission app; not every row is implemented by the minimal flow above.

| Fault-Injection Scenario | Setup | Required Outcome | Negative Assertion |
|---|---|---|---|
| Telemetry goes down | Sink throws defined outage error | Navigation continues; dropped-sample count rises | Draft unchanged |
| Invalid form data | Missing required field or bad format | Stays on input step with field errors | Submission service not called |
| Permission revoked | Revoke permission before confirmation request | Denied per policy | Application not persisted |
| Service temporarily fails | Stub fails before commit | Moves to recovery state or stays at defined step | Success not reported |
| Service commits then times out | Write succeeds but response is lost | Looks up by business key before retrying | Second record not created |
| Unsupported event | Send event with no transition in current state | Error handled per application policy | Does not enter privileged step |
| Subflow ends | Child flow returns outcome to parent | Parent continues along right branch | Root completion not recorded prematurely |
| Execution expired | Request carries key no longer resolvable | Defined recovery or restart response | Another user's draft not reused |
| Two requests on same execution | Coordinate two requests through sync barrier | Contention handled per repository | Duplicate business write prevented |
| Cleanup fails | Primary operation fails and resource close also fails | Primary error trace preserved | Secondary error does not mask root cause |

For each row, record: pre-request data, fault injection point, user-visible result, post-processing state or outcome, durable data state, and remaining open resources. Simply asserting "an exception was thrown" does not prove the error policy was enforced properly.

## 8. Testing Actions, Validation, and Handlers on Error Branches

### 8.1. Distinguishing Expected Errors from Technical Exceptions

For example, a service detecting an expired application is an expected business result. The application can convert that result into an `expired` event and route to the appropriate state. An unexpected connection drop is a technical error; the action or exception handler is responsible for translating it into a recoverable state if policy allows.

Never catch every `RuntimeException` in a listener and treat the flow as recovered. A listener only observes errors; it does not replace action and handler contracts. Recovery branches must be verified by actually triggering the failure in the running action.

A Given/When/Then specification:

```text
Given:
  Flow is at review, draftId = draft-42.
  Form is valid; user is authorized to submit.
  Service is configured to fail transiently before writing data.
When:
  User fires the confirm event.
Then:
  Flow enters submissionUnavailable per handler configuration.
  draftId remains draft-42.
  User receives a retryable message.
  No application is persisted; no completion notification is sent.
When:
  Service recovers and user fires the retry event.
Then:
  Flow reaches the success outcome.
  Exactly one application and one corresponding business side effect exist.
```

This is a specification to implement for a business flow having `submissionUnavailable` and `retry`, not a test directly runnable against the XML in section 6.

### 8.2. Checking Binding and Validation at the Right Layer

Standalone validators can be tested with a model and message context. Flow tests should add verification that failed validation keeps the user in the right state, preserves the draft, and skips the submission action. HTTP tests must submit raw values such as malformed dates to test binding/conversion prior to validation.

If a unit test constructs a valid date object directly and puts it on the model, it never tests failing to parse user-entered strings into dates. Likewise, injecting `confirm` directly does not prove submit buttons and parameter names on the page are wired properly.

### 8.3. Preserving the Root Cause of Errors

When an action's exception is wrapped by the framework, tests should identify the business or technical cause along the cause chain rather than locking down the wrapper's entire message text. Also verify which outcome the handler routed the flow to. If an error was unhandled, never keep calling `resume` on that execution assuming the engine automatically rolled back all state.

Resource-cleanup failures need an explicit rule: keep the original failure as the primary cause and log/record the cleanup failure via the appropriate application mechanism. A test injecting two simultaneous errors catches cases where cleanup masks the failure that originally broke the request.

## 9. Subflows, Scopes, and Execution Save/Restore

### 9.1. A Subflow Is Not Root Flow Termination

For a journey `application → verifyAddress → application`, write at least two tests: child flow verifies successfully, and child flow is cancelled. A telemetry listener may log both sessions. A listener emitting "application completed" must explicitly check for the root session and a success outcome.

Verify child-flow output mapping, the parent flow's next state, completion-notification count, and that child-only data does not accidentally leak into parent data. Cancelling a child flow does not automatically mean cancelling the entire root flow.

### 9.2. Choosing Scopes by Data Lifetime

| Data | Expected Lifetime | Meaningful Test |
|---|---|---|
| Timestamp measuring one request | Within the request | Later request does not read previous request's timestamp |
| Form for one step | While in corresponding `view-state`, per model design | Leaving step and returning follows expected initialization policy |
| Current flow's draft | Within the flow session | Advancing steps preserves draft; another execution cannot read it |
| Parent/child shared data | Within conversation if designed that way | Child flow reads/writes only permitted attributes |
| Non-serializable resources | Managed by services or infrastructure | Never placed into execution snapshots |

Never keep `RequestContext`, HTTP requests, or user models in singleton fields for convenience in later callbacks. Correlation data should follow the appropriate scope or a clearly designed service.

### 9.3. Round-Trip Through the Real Repository

If execution storage uses serialization, checking `Serializable` alone is not enough. Test the full sequence: start → pause → save → restore via the deployment mechanism → resume. Verify required data remains intact and listeners keep running as configured after restoration.

The factory has dedicated APIs to restore transient execution state; therefore, simply serializing and deserializing a plain Java object does not faithfully represent the real repository process. See [FlowExecutionImplFactory 3.0.0](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/engine/impl/FlowExecutionImplFactory.html).

When testing expiration, trigger the exact execution-loss or session-expiration condition used by your infrastructure. Errors can occur before flow callbacks ever run, so do not assume `exceptionThrown` in a listener sees every key-lookup failure. Verify MVC-layer responses and durable data state.

## 10. Retries and Preventing Duplicate Side Effects

Suppose the service created the application, yet the response timed out. The user retries, the callback runs again, and a second email goes out. A test that only simulates pre-write failures misses this case.

Build three distinct scenarios:

1. Failure before commit: retry can complete the unfinished operation.
2. Commit succeeded, response lost: retry must recognize the already-completed operation via a stable key.
3. Two requests attempt execution simultaneously: the persistence or service layer must enforce deduplication under contention.

Deduplication keys should be tied to the business operation, such as `(draftId, operationId)`, per application design. Never treat a navigation execution key as a stable business key across restorations or restarts.

```text
Given: operationId op-17 has not been executed yet.
When: service saves the application and then simulates a lost response.
And: retry request reuses operationId op-17.
Then: new application count = 1.
And: returned result matches the created application.
And: business notifications emitted per policy = 1.
```

An in-memory listener does not provide exactly-once processing guarantees on its own. If the application needs that guarantee, place the mechanism at the right transaction boundary—such as a unique constraint or outbox per system requirements—and test it against a real database and message publisher.

Never move application-submission business logic into a listener just to reuse a termination callback. Actions/services should express business work; listeners observe outcomes or enforce declared cross-cutting policies.

## 11. Testing Configuration, Concurrency, and Determinism

### 11.1. Proof That the Listener Is Truly Registered

Unit tests and flow fixtures that attach the listener manually can both pass even if production configuration forgot the bean. Write a test using the real application context to launch the target flow through the executor and observe the sink. For a listener scoped to a group of flows, add an out-of-group flow to verify the filter condition.

If multiple listeners affect authorization, tracing, or resources, test their combined behavior with the real configuration. Do not rely on bean declaration order unless the system enforces an explicit ordering contract.

### 11.2. Concurrency Across Two Executions vs. One Execution

Separate two scenarios:

- Two different executions sharing a singleton listener: verify draft/user identities never mix and the sink is safe under concurrent use.
- Two requests operating on the same execution: verify repository locking/conflict behavior together with business-layer deduplication.

Use latches or barriers to create exact overlap points, set timeouts, and always release test resources. Never use `Thread.sleep()` hoping two requests collide. Testing concurrency on a fixture using a non-synchronized list produces false failures, so switch to an appropriate fixture before concurrency testing.

### 11.3. Factors That Make Tests Flaky

Inject a clock into timing extensions instead of comparing against real wall-clock time. Use fixed IDs or a controllable ID generator. If using asynchronous queues, await conditions with finite timeouts and emit diagnostic details on timeout.

Each test needs its own sink and fault state; never use a static flag that causes parallel tests to interfere with each other. Resetting external test resources afterward must be scoped by that test's own identifier.

## 12. Practice Exercise and Completion Criteria

Start with the flow and listener from sections 5–6, then extend them in a test project:

1. Add an application-submission action and a recovery state supporting a `retry` event.
2. Write specifications for both pre-commit failure and post-commit failure with a lost response.
3. Add an address-verification subflow; verify cancelling the child flow does not trigger root completion.
4. Add form binding/validation and verify the service is not called when data is invalid.
5. Verify the listener is registered via the executor configuration used by the HTTP application.
6. Test execution expiration through the repository, then verify the MVC response.

Acceptance criteria:

- Every requirement asserts outcomes and side effects, not just callback counts.
- Faults can be injected deterministically without relying on a live external outage.
- The recovery branch proves the draft remains intact and subsequent requests follow defined behavior.
- Tests clearly distinguish child flows, parent flows, and durable state.
- Retries never duplicate already-completed operations.
- The test suite states clearly what scope was verified: unit, flow, configuration, repository, or HTTP.

A trustworthy extension has a contract clear enough to swap implementations while preserving what users observe: accurate navigation, errors handled per policy, zero cross-session data leakage, and business operations never executed twice.
