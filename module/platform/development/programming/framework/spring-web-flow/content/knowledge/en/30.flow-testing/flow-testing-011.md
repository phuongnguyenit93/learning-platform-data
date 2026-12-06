# Mocking Subflows with Inputs and Outputs

## 1. Lesson Objectives

A parent flow often delegates part of a journey to a child flow: selecting an address, verifying details, picking a payment method, or accepting terms. When testing the parent flow, running all UI steps and services of the child flow makes tests long, makes error conditions hard to trigger, and causes failures due to changes outside the parent flow's responsibility.

Mocking a subflow lets you test the boundary between two flows. The engine still executes the parent flow and the call/return mechanism, while the subflow is replaced by a minimal definition that asserts incoming inputs and returns test-controlled outcomes and outputs.

Within **SPRING_WEB_FLOW**, this lesson helps you:

- Distinguish inputs, outcomes, and outputs in a subflow call.
- Register a mock subflow under the exact flow ID called by the parent flow.
- Prove data passes from parent flow scope into the subflow's inputs.
- Return data from a mock end-state and verify the parent flow receives and uses it properly.
- Test success, cancellation, retryable error, and missing-data branches.
- Identify the limitations of tests using mock subflows regarding binding, validation, scopes, sessions, and Spring MVC integration.

Examples use **Spring Web Flow 3.0.0** as the API baseline for consistent signatures. The test support extends `junit.framework.TestCase`, so test methods are named `test...`. The project needs Spring Web Flow, compatible dependencies, and support for running this style of JUnit test; if running solely on JUnit Platform, configure the corresponding support. This is illustrative code for practicing in a sample project, not code compiled or executed during lesson authoring.

## 2. Three Independent Parts of a Subflow Contract

Consider an application creation journey with an address verification step:

```mermaid
flowchart LR
    A[Parent flow: editAddress] -->|event verify| B[subflow-state verifyAddress]
    B -->|draftId, localeTag| C[Subflow verify-address]
    C -->|verified + addressToken| D[Parent flow: review]
    C -->|cancelled| A
    C -->|retryable| E[Parent flow: verificationUnavailable]
```

There are three distinct parts to test:

| Contract part | Example | Meaning |
|---|---|---|
| Input | `draftId = 42L`, `localeTag = "vi-VN"` | Data passed by parent flow when launching the subflow |
| Outcome | `verified`, `cancelled`, `retryable` | Ending result used to choose the parent flow's transition |
| Output | `addressToken = "addr-ok-42"` | Data returned alongside the ending outcome |

An outcome is not an attribute name containing the whole result. Outputs can contain multiple fields, yet an outcome is still needed to pick the branch. Two calls both returning `verified` can carry two different tokens.

In this model, the subflow's `verified` end-state produces an end result with ID `verified`. When the subflow finishes, the parent flow resumes; the whole execution only ends if the root flow also reaches an end-state. See [EndState 3.0.0 Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/engine/EndState.html).

### 2.1. Define the Contract Before Writing the Stub

Illustrative contract for `verify-address`:

| Element | Rule |
|---|---|
| Flow ID | `verify-address` |
| Input `draftId` | Required, type `Long`, identifies the application to verify |
| Input `localeTag` | Required in this example, type `String` |
| Outcome `verified` | Must include non-empty string `addressToken` |
| Outcome `cancelled` | No new token; return to address editing |
| Outcome `retryable` | No new token; allow the user to retry |
| Internal attributes | Must not automatically copy into parent flow scope |
| Result missing token | Parent flow must transition to the invalid-result branch |

The non-empty token rule is a policy of this example, not a built-in Spring Web Flow rule. Likewise, `retryable` is an application-chosen outcome name.

### 2.2. Mocks, Stubs, and Minimal Real Flows

In this lesson, the "mock subflow" is a real engine `Flow` object containing very few states. It acts as a stub by returning predetermined results, and acts as a mock by asserting incoming inputs. There is no need to use Mockito to replace the engine itself.

This approach tests that the parent flow genuinely invokes the subflow and handles its returned result. If you merely insert `addressToken` directly into the parent flow's scope and jump to `review`, you bypass the very boundary you want to test.

## 3. Parent Flow Used in This Lesson

Illustrative resource: `src/test/resources/flows/application-flow.xml`.

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      start-state="editAddress">

    <input name="draftId" type="long" required="true"/>
    <input name="localeTag" type="string" required="true"/>

    <view-state id="editAddress">
        <transition on="verify" to="verifyAddress"/>
    </view-state>

    <subflow-state id="verifyAddress" subflow="verify-address">
        <on-entry>
            <set name="flowScope.addressToken" value="null"/>
        </on-entry>

        <input name="draftId" value="flowScope.draftId"/>
        <input name="localeTag" value="flowScope.localeTag"/>

        <transition on="verified" to="checkAddressResult">
            <set name="flowScope.addressToken"
                 value="currentEvent.attributes.get('addressToken')"/>
        </transition>
        <transition on="cancelled" to="editAddress"/>
        <transition on="retryable" to="verificationUnavailable"/>
    </subflow-state>

    <decision-state id="checkAddressResult">
        <if test="flowScope.addressToken != null and flowScope.addressToken.length() > 0"
            then="review" else="invalidSubflowResult"/>
    </decision-state>

    <view-state id="review">
        <transition on="edit" to="editAddress"/>
        <transition on="confirm" to="done"/>
    </view-state>

    <view-state id="verificationUnavailable">
        <transition on="retry" to="verifyAddress"/>
        <transition on="edit" to="editAddress"/>
    </view-state>

    <view-state id="invalidSubflowResult">
        <transition on="edit" to="editAddress"/>
    </view-state>

    <end-state id="done"/>
</flow>
```

The parent flow has two input layers: inputs launching the root flow, and inputs specifically for calling `verify-address`. Tests need to verify both layers, because passing valid inputs into the root flow does not prove expressions in `subflow-state` pulled the right data.

Any old token is cleared upon entering `verifyAddress`. This policy prevents cancellation or error results from being mistaken for still having a valid token. If an application intends to preserve old tokens, that token's validity rules must be designed and tested separately.

The output is copied into flow scope only on the `verified` transition. Use `currentEvent.attributes.get('addressToken')` to read the ending attribute. Do not use a request parameter to pretend it is a subflow output.

The `decision-state` checks for null or empty on a string token. It does not validate full structure, ownership, authenticity, or protect against every bad data type. In a real application, those checks belong to the result validation contract and related services.

Syntax for `on-entry`, `input`, transitions, and end-states belongs to Web Flow's XML language; compare structure against the [Spring Web Flow 3.0.0 schema](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.0/spring-webflow/src/main/resources/org/springframework/webflow/engine/model/builder/xml/spring-webflow.xsd).

## 4. Subflow Substitution Hook in Tests

`MockFlowBuilderContext.registerSubflow(Flow)` registers a subflow in the registry used when building and running the flow under test. The fake flow definition must have an ID matching `subflow="verify-address"`. Registering a bean named `verify-address` is not equivalent to registering a flow definition. See [MockFlowBuilderContext 3.0.0 Javadoc](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/test/MockFlowBuilderContext.html).

The test support also allows accessing the registry via `getFlowDefinitionRegistry()`. Pick one consistent registration mechanism in the fixture to avoid ambiguity about which definition is active. The official guide shows an example of registering a mock subflow to assert inputs and return outcomes in [Mocking a subflow](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/testing.html#testing-subflows).

Distinguish two mappers:

| Mapper in fixture | Source | Target | Role |
|---|---|---|---|
| `Flow.setInputMapper(...)` | Subflow's input map | Subflow's context | Assert inputs and prepare local data |
| `EndState.setOutputMapper(...)` | Context when subflow ends | New output map | Produce data returned to parent flow |

In the end-state's output mapper, the target is the output map, not the parent flow's flow scope. You can inspect this detail in [EndState 3.0.0 source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.0/spring-webflow/src/main/java/org/springframework/webflow/engine/EndState.java).

## 5. Complete Fixture: Receiving Inputs, Returning Outcomes and Outputs

The class below together with the XML in section 3 forms the main test example. The resource path uses `createFileResource()` and assumes tests run from the sample project's root directory.

```java
package example.webflow;

import org.springframework.binding.mapping.Mapper;
import org.springframework.binding.mapping.MappingResults;
import org.springframework.webflow.core.collection.AttributeMap;
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.core.collection.MutableAttributeMap;
import org.springframework.webflow.engine.EndState;
import org.springframework.webflow.engine.Flow;
import org.springframework.webflow.engine.builder.support.FlowDefinitionResource;
import org.springframework.webflow.engine.builder.support.FlowDefinitionResourceFactory;
import org.springframework.webflow.execution.RequestContext;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.MockFlowBuilderContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class ApplicationSubflowTest extends AbstractXmlFlowExecutionTests {
    private String childOutcome;
    private String childToken;
    private int childStarts;
    private Object receivedDraftId;
    private Object receivedLocaleTag;

    @Override
    protected void setUp() throws Exception {
        super.setUp();
        childOutcome = "verified";
        childToken = "addr-ok-42";
        childStarts = 0;
        receivedDraftId = null;
        receivedLocaleTag = null;
    }

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory factory) {
        return factory.createFileResource(
            "src/test/resources/flows/application-flow.xml");
    }

    @Override
    protected void configureFlowBuilderContext(
            MockFlowBuilderContext builderContext) {
        builderContext.registerSubflow(createAddressSubflow());
    }

    private Flow createAddressSubflow() {
        Flow child = new Flow("verify-address");
        child.setInputMapper(new Mapper() {
            @Override
            public MappingResults map(Object source, Object target) {
                AttributeMap<?> input = (AttributeMap<?>) source;
                receivedDraftId = input.get("draftId");
                receivedLocaleTag = input.get("localeTag");
                childStarts++;

                assertEquals(Long.valueOf(42L), receivedDraftId);
                assertEquals("vi-VN", receivedLocaleTag);

                RequestContext childContext = (RequestContext) target;
                childContext.getFlowScope().put(
                    "childInternal", "not-an-output");
                return null;
            }
        });

        EndState result = new EndState(child, childOutcome);
        result.setOutputMapper(new Mapper() {
            @Override
            @SuppressWarnings("unchecked")
            public MappingResults map(Object source, Object target) {
                MutableAttributeMap<Object> output =
                    (MutableAttributeMap<Object>) target;
                if (childToken != null) {
                    output.put("addressToken", childToken);
                }
                return null;
            }
        });
        return child;
    }

    private void startApplication() {
        LocalAttributeMap<Object> input = new LocalAttributeMap<>();
        input.put("draftId", Long.valueOf(42L));
        input.put("localeTag", "vi-VN");
        startFlow(input, new MockExternalContext());
        assertCurrentStateEquals("editAddress");
    }

    private void signal(String eventId) {
        MockExternalContext request = new MockExternalContext();
        request.setEventId(eventId);
        resumeFlow(request);
    }

    public void testVerifiedMapsOutputAndResumesParent() {
        startApplication();

        signal("verify");

        assertEquals(1, childStarts);
        assertEquals(Long.valueOf(42L), receivedDraftId);
        assertEquals("vi-VN", receivedLocaleTag);
        assertActiveFlowEquals(getFlow().getId());
        assertCurrentStateEquals("review");
        assertFlowExecutionActive();
        assertEquals("addr-ok-42", getFlowScope().get("addressToken"));
        assertEquals(Long.valueOf(42L), getFlowScope().get("draftId"));
        assertFalse(getFlowScope().contains("childInternal"));
    }

    public void testCancelledReturnsToEditWithoutOldToken() {
        childOutcome = "cancelled";
        childToken = null;
        startApplication();
        getFlowScope().put("addressToken", "old-token");

        signal("verify");

        assertEquals(1, childStarts);
        assertCurrentStateEquals("editAddress");
        assertFlowExecutionActive();
        assertNull(getFlowScope().get("addressToken"));
        assertEquals(Long.valueOf(42L), getFlowScope().get("draftId"));
    }

    public void testRetryableKeepsDraftAndOffersRetry() {
        childOutcome = "retryable";
        childToken = null;
        startApplication();

        signal("verify");

        assertEquals(1, childStarts);
        assertCurrentStateEquals("verificationUnavailable");
        assertFlowExecutionActive();
        assertNull(getFlowScope().get("addressToken"));
        assertEquals(Long.valueOf(42L), getFlowScope().get("draftId"));
    }

    public void testVerifiedWithoutOutputIsRejected() {
        childOutcome = "verified";
        childToken = null;
        startApplication();

        signal("verify");

        assertEquals(1, childStarts);
        assertCurrentStateEquals("invalidSubflowResult");
        assertNull(getFlowScope().get("addressToken"));
    }

    public void testVerifiedWithEmptyTokenIsRejected() {
        childToken = "";
        startApplication();

        signal("verify");

        assertCurrentStateEquals("invalidSubflowResult");
        assertEquals("", getFlowScope().get("addressToken"));
    }

    public void testRootEndsOnlyAfterParentConfirm() {
        startApplication();
        signal("verify");
        assertCurrentStateEquals("review");
        assertFlowExecutionActive();

        signal("confirm");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("done");
    }
}
```

### 5.1. Why Does the Subflow Only Need One End-State?

The first state added to a `Flow` becomes its start state unless specified otherwise. Thus the end-state created here acts as both the entry point and exit point of the stub. The engine invokes the subflow, runs the input mapper, enters the end-state, produces output, and resumes the parent flow within the same event turn. You can check start-state behavior in [Flow 3.0.0 source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.0/spring-webflow/src/main/java/org/springframework/webflow/engine/Flow.java).

After `signal("verify")`, the parent flow is already in `review`, `editAddress`, `verificationUnavailable`, or `invalidSubflowResult` depending on the scenario. Do not expect this immediate stub to still be active to receive another event.

### 5.2. What Is the Input Mapper Verifying?

The mapper reads the exact data at the subflow's input boundary. If the parent flow accidentally renames the input to `draft`, reads from the wrong scope, or passes string `"42"` instead of a `Long`, assertions in the fixture catch the contract violation.

The input mapper's target is the subflow's context. `childInternal` is placed in the subflow's flow scope to prove it does not leak into the parent flow's scope upon return.

The stub's mapper does not declare the full conversion, validation, and input mapping of the real subflow. Asserting `Long` here proves the parent flow sent a `Long`; it does not prove the real subflow converts HTTP strings into numbers properly.

### 5.3. Why `return null` in the Mapper?

`Mapper.map()` returns `MappingResults`. In this hand-written fixture, mapping is performed directly without creating a mapping-results object, so it returns `null`. This is not the subflow's business output. The business output lives in the target map populated by the mapper.

The sample does not generate mapping error results. To test structured mapping errors, configure an appropriate mapper or XML flow rather than using `null` to represent errors. How `EndState` checks mapper results before terminating can be inspected in [EndState source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.0/spring-webflow/src/main/java/org/springframework/webflow/engine/EndState.java).

### 5.4. Limitations of a Fixture Using Scenario Fields

`childOutcome` is read when building the end-state definition, while `childToken` is read when the output mapper runs. Therefore, in the main tests, always configure the scenario before `startApplication()` to avoid depending on flow-build timing.

The fixture stores received values in fields of a single test object and is designed for isolated per-test execution. Never share this fixture across concurrent executions. Real application flow definitions can be reused, so never move fields like `receivedDraftId` into production beans and store user data there.

## 6. Each Test Must Prove One Data Flow Path

A complete test for the `verified` branch should read like this:

```text
Given:
  Root flow receives draftId = 42L and localeTag = vi-VN.
When:
  User fires the verify event.
Then:
  verify-address receives exact draftId and localeTag.
And:
  Subflow ends with outcome verified.
And:
  Output contains addressToken = addr-ok-42.
And:
  Parent flow copies the token into flow scope and transitions to review.
And:
  Root execution remains active; draftId is unchanged.
```

If you only assert state `review`, you can miss a bug where the parent reuses an old token. If you only assert the token, you can miss transitioning to the wrong branch. If the stub does not check inputs, the test can pass even when the parent passes the wrong application.

Three observation points complement one another: the subflow's inputs, the result after returning to the parent, and data that must not change.

`startFlow`, `resumeFlow`, and active flow, state, and outcome assertions are documented in [AbstractFlowExecutionTests 3.0.0](https://docs.spring.io/spring-webflow/docs/3.0.0/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html).

## 7. Distinguishing Outputs from Mutating Scope Directly

These three operations look similar yet test very different things:

```java
// Prepare parent flow input data in an isolated test.
getFlowScope().put("draftId", Long.valueOf(42L));

// Prepare internal data inside the subflow's input mapper.
childContext.getFlowScope().put("childInternal", "not-an-output");

// Produce return data in the subflow end-state's output mapper.
output.put("addressToken", "addr-ok-42");
```

Only the last line models output data crossing the subflow termination boundary. If a test calls `getFlowScope().put("addressToken", ...)` on the parent flow and then asserts that exact value, the output mapping may never have executed.

In the example, the parent flow reads output from the ending event's attributes. Spring Web Flow also supports output mapping declarations on `subflow-state`; where you place the mapping should reflect whether the data applies to every outcome or only one branch. The XML in this lesson puts the mapping on the `verified` transition so receiving the token is explicitly tied to the success branch.

Do not arbitrarily read `currentEvent` on a later request assuming it is still the subflow's ending event. Data needed longer must be saved to an appropriate scope at the moment the result is received.

## 8. Cancellation, Retry, and Invalid-Result Scenarios

### 8.1. Cancellation Does Not Mean a Technical Error

`cancelled` is a business outcome. The parent flow returns to `editAddress` and keeps `draftId`; the overall execution remains active. Cancellation tests must confirm no stale success token remains if policy requires clearing tokens when restarting verification.

If the parent flow has actions that save applications or send notifications in later steps, add a service spy to assert a zero call count after cancellation. Checking only the state is insufficient to prove no side effects occurred on transitions.

### 8.2. A `retryable` Outcome Is Not an Exception

A stub returning `retryable` simulates the subflow handling a situation and terminating cleanly. It does not test exception handlers in either the subflow or the parent flow.

To test a technical error propagating out of a subflow, build another fixture whose action deliberately throws an exception, paired with matching handlers in the flow under test. Then assertions must verify the recovery state, messages, and preserved data. Do not have a stub return an outcome and claim you tested exception catching.

### 8.3. Retrying Within the Same Execution

A recovery test requires at least two subflow invocations:

```text
Attempt 1:
  input draftId = 42L
  outcome retryable
  no token
  parent flow at verificationUnavailable
Attempt 2, after retry event:
  input still draftId = 42L
  outcome verified
  output addressToken = addr-ok-after-retry
  parent flow at review
```

The main fixture selects a single end-state at build time, so reassigning a field after the first call will not change its outcome automatically. You can build a multi-branch stub with an action-state selecting outcomes per invocation count, or swap the definition in the registry before the next call using a fixture-controlled API. When swapping in the registry, confirm the next call genuinely looks up the updated definition instead of silently depending on caching or subflow resolution timing.

An easy approach for advanced practice is building a stub starting with an action-state that counts calls and routes to the matching end-state. Tests must verify inputs on both attempts; checking only the first attempt can miss losing `draftId` on retry.

### 8.4. Missing, Empty, or Wrong-Type Outputs

The main tests illustrate two cases: missing `addressToken` key and an empty string token. Do not collapse them into one test if the contract distinguishes the two cases.

For wrong-type tokens, such as a number instead of a string, a `decision-state` calling `.length()` can raise an expression error. If product requirements demand routing any invalid-type result to `invalidSubflowResult`, add explicit type/result checks and matching tests. Never assume a `null` check protects against all malformed data.

### 8.5. Unsupported Outcomes

If the subflow returns `unexpected`, the sample parent flow has no transition for that result. This is a contract or configuration bug, not a default success case.

A negative test should trigger this exact outcome and assert the routing error per your SWF version's API. Do not use a catch-all "any exception passes" assertion: a missing XML file or failed input assertion is not proof that an unknown outcome was caught.

If the application defines a fallback branch, tests must confirm that fallback does not bypass data checks or advance the user to confirmation without valid verification.

## 9. Separate Scopes Do Not Mean Object Copying

Parent and child flows have separate flow scopes, yet a mutable object passed as an input can still be the exact same reference in memory. If you pass `AddressForm` directly into the subflow and the subflow mutates it, cancelling the subflow does not automatically undo changes to that object.

Design flaw example:

```text
Parent flow holds addressForm.
Parent flow passes the same addressForm into subflow.
Subflow modifies addressForm.street.
User cancels.
Parent flow receives cancelled, yet addressForm.street has already changed.
```

Depending on the contract, pass an ID and let the subflow work on a draft, pass a copy, or use immutable objects. Tests must check model behavior after `cancelled`, not merely key existence in scope.

The main sample passes `Long` and `String` to focus on mapping. It does not prove copying or rollback for mutable models. Do not treat conversation scope as a substitute for output mapping just so both flows can read a token; doing so couples the contract to shared state and can mask missing outputs.

## 10. Keeping the Stub Aligned with the Real Subflow

The mock subflow could return `verified` with `addressToken`, while the real subflow changed its outcome to `confirmed` and its output to `verificationResult`. The parent flow test suite stays green unless there is testing linking both sides.

Maintain three complementary test groups:

| Group | Which flows run? | Responsibility |
|---|---|---|
| Parent flow with stub | Real parent flow, mock subflow | Outgoing inputs and reaction to outcomes/outputs |
| Standalone subflow | Real subflow, mock external services | Required inputs, validation, real outcomes and outputs |
| Contract integration | Real parent flow and real subflow | Flow IDs, input/output names, types, and exit branches stay aligned |

In standalone subflow tests, launch with contract-compliant data, run to a real end-state, and assert the ended execution's outcome and output. Do not use flow scope after the session ends as proof of output; read outputs from the execution's outcome or observe them in the parent flow during integration tests.

Keep fixtures focused—do not duplicate the entire child workflow inside the stub. Whenever the contract changes, update both provider and consumer sides. When multiple parent flows share one subflow, shared contract test data can reduce drift, provided tests against the real subflow still confirm that data remains accurate.

## 11. When You Need to Mock a Subflow with a Wait State

An immediate-ending stub is great for testing mappings and transitions upon return. It does not simulate the period during which a user interacts with the subflow.

When pause/resume needs testing, use a minimal subflow containing a view-state waiting for an event:

```text
verify-address
  waits at chooseAddress
  event accept  → end-state verified, with output
  event cancel  → end-state cancelled, no output
```

The assertion sequence then differs from the immediate example:

1. Start the parent flow and send `verify`.
2. Assert the active flow is `verify-address` and current state is `chooseAddress`.
3. Send `accept` to the active execution.
4. Assert the active flow returned to the parent flow, state is `review`, and the token was received.

With a wait-state fixture, events sent after step 2 are processed inside the active subflow. Sending a parent flow event at that moment is a navigation bug worth testing, not a reason to force current state back to the parent flow.

To test snapshots, session timeouts, or execution keys, use the appropriate repository and HTTP integration tests. Stubs inside flow tests do not by themselves prove data survives serialization, session timeout, or two concurrent tabs.

## 12. Failure Diagnosis Table

| Symptom | Common cause | What to check |
|---|---|---|
| Subflow not found | Wrong flow ID or wrong registry | `subflow` in XML and `new Flow(...)` |
| Input received `null` | Wrong input name, wrong scope, or uninitialized | Expressions in `subflow-state` and root inputs |
| Received `"42"` instead of `42L` | Type mismatch or skipped required conversion | Type contracts on both sides |
| Reached `review` with wrong token | Stale token or direct write to parent scope | Clearing stale data, output mapper, and transition |
| Stub received right input but real subflow fails | Stub skipped real subflow's input rules | Standalone subflow tests and contract integration tests |
| Root ended prematurely | Parent transition goes straight to an end-state | Assert execution stays active after subflow returns |
| Retry test always returns old error | Stub chose end-state once at build time | Per-invocation outcome selection mechanism |
| Data still changed after cancel | Passed the same mutable object | Model references and cancel/rollback rules |
| Test passes even with XML mapping deleted | Fixture manually populated parent scope | Where output is written and how subflow triggers |
| Discrepancy between test and HTTP | Test skips forms, MVC, keys, or sessions | Test at the corresponding integration boundary |

To test the strength of your suite, temporarily remove an input mapping or rename an output in your practice project and rerun the affected tests. A contract test must fail on changes that break that contract; this is a self-check on assertion quality, not a requirement to set up full mutation testing for every exercise.

## 13. Practice Exercise

Starting from the main XML and fixture, complete these steps:

1. Change test data to `draftId = 73L`, adjusting the token and assertions to prove the fixture does not accidentally rely on one hardcoded ID.
2. Add a `verificationProvider` output and verify the parent flow only receives it when the outcome is `verified`.
3. Add a cancellation test after a prior successful verification, ensuring the old token is not reused after the user edits the address.
4. Build a stub for the sequence `retryable → verified`; verify both attempts receive the same draft and the root only ends after `confirm`.
5. Create a minimal real subflow to verify required inputs and output names still match the stub.
6. If the model is mutable, test the scenario where the subflow mutates the model and then cancels, enforcing the chosen data-preservation policy.

Completion criteria:

- The parent flow runs via the engine and invokes the subflow through the registry under the exact flow ID.
- Tests observe inputs actually entering the subflow, including key values and types.
- Outcomes and outputs are produced through an end-state, not injected directly into parent scope.
- Assertions check states, returned data, and whether execution remains active or has ended.
- Coverage includes cancel, retry, and missing-data branches.
- Complementary tests against the real subflow prevent stub contract drift.
- Test scope is stated accurately: immediate stubs do not test form binding, internal validation, HTTP sessions, or production repositories.

Mocking subflows is effective when it clarifies the parent flow's responsibilities: sending the right data, interpreting results properly, and continuing the right journey. The smaller the stub and the more explicit the contract, the easier tests are to maintain while catching bugs at the critical boundary between two flows.
