# Verifying Data in flowScope and conversationScope

A flow that transitions correctly from an input page to a confirmation page can still be broken: a draft gets recreated, a subflow overwrites parent data, or two journeys share a mutable collection. Therefore, Spring Web Flow testing needs to verify both the current state and the data left behind by each step.

This lesson belongs to the **Flow Testing** chapter of the `SPRING_WEB_FLOW` module, focusing on verifying data in `flowScope` and `conversationScope` during startup, event processing, subflow calls, and journey completion. That way, navigation logic and data contracts are verified directly inside the flow instead of being inferred solely from controllers or HTML.

Examples use **Spring Web Flow 3.0.1** as the API baseline. The Java snippets rely on `AbstractFlowExecutionTests`, which extends `junit.framework.TestCase`: test methods take the form `public void test...()`. If the project runs on JUnit Platform, provide an engine that supports this JUnit style, such as Vintage; do not assume they become Jupiter tests simply by adding JUnit 5 `@Test`. [AbstractFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.html)

## 1. Identify the Right Data Scope Before Writing Assertions

`flowScope` is tied to **an active flow session**. The parent flow has a flow session; each subflow invocation creates a child flow session with its own flow scope. When a subflow is active, `getFlowScope()` in the test support reads the active subflow's scope, not always the root flow's scope.

`conversationScope` belongs to **an entire flow execution**, shared across the root flow and child flow sessions. This contract is defined directly by `FlowExecutionContext`. [FlowExecutionContext API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowExecutionContext.html)

| Question | `flowScope` | `conversationScope` |
| --- | --- | --- |
| Who owns the data? | A single flow session | The entire flow execution |
| Does data survive across two view-states of the same flow? | Yes, unless explicitly modified or removed by the app | Yes, unless explicitly modified or removed by the app |
| Do parent flow and subflow share the same map? | No | Share the execution's conversation map |
| What happens when the subflow ends? | Child flow scope is no longer active; parent resumes with parent scope | Conversation continues with the root flow |
| When creating another independent root execution? | Gets a new scope | Gets a new conversation scope |

Do not equate conversation scope with the entire HTTP session. A single HTTP session can contain multiple independent journeys. Data shared within one flow tree does not automatically become data shared across every flow for that user.

```mermaid
flowchart TD
    E[Flow execution checkout] --> C[Shared conversationScope]
    E --> P[Parent flow session]
    P --> PF[Parent flowScope: draft and parentOnly]
    P --> S[Subflow session address]
    S --> SF[Child flowScope: selectedAddress and childOnly]
    P -. uses .-> C
    S -. uses .-> C
    S --> O[Output addressId]
    O --> M[Parent maps output into draft]
```

According to the lifecycle described in Web Flow documentation, flow scope starts and ends with its corresponding flow; conversation scope starts with the top-level flow and ends with that top-level flow. Data persisted between requests must also be compatible with the serialization/session replication mechanism in use. [Variable Scopes Documentation](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#variable-scopes)

## 2. Designing Assertions Around the Data Contract

For each event, determine five things beforehand:

1. Which flow will be active after the event?
2. Which state will be selected?
3. Which keys must be present, in which scope, and with what values?
4. Which keys must remain unchanged or stay absent from other scopes?
5. If a flow ends, what data must be returned via outputs?

For example, when opening an address-selection subflow, the requirement is not just reaching `editAddress`. You need to know the parent's draft stays intact, the child receives the right order ID, and the child's temporary data does not leak into the parent's map.

A weak assertion:

```java
assertNotNull(getFlowScope().get("draft"));
```

It does not show whether the draft belongs to the right flow, has the right type, or still retains the chosen quantity. A clearer check when the parent flow is active:

```java
assertActiveFlowEquals("checkout");
assertCurrentStateEquals("review");
assertTrue(getFlowScope().contains("draft"));
assertTrue(getFlowScope().get("draft") instanceof java.util.Map);
```

Then assert each business-relevant field. There is no need to compare the entire map if it also contains fields unrelated to the behavior under test.

`assertNull(scope.get("key"))` also does not always express "key does not exist": a map can contain a key mapped to `null`. When the contract requires the key to be absent, use `assertFalse(scope.contains("key"))`.

## 3. Illustrative Fixture: Checkout Calling an Address-Selection Subflow

The filenames below represent a suggested practice project structure, not files required to exist in the lesson module:

```text
src/test/resources/flows/
    checkout-flow.xml
    address-flow.xml
src/test/java/example/webflow/
    CheckoutScopeTests.java
```

The fixture uses maps, collections, and strings to focus on scopes. A real application can substitute appropriate DTOs or JavaBeans.

### Parent Flow: checkout-flow.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="orderId" value="flowScope.orderId" required="true"/>

    <on-start>
        <set name="flowScope.draft" value="new java.util.LinkedHashMap()"/>
        <set name="flowScope.draft['quantity']" value="1"/>
        <set name="flowScope.status" value="'parent'"/>
        <set name="flowScope.parentOnly" value="'keep-parent-data'"/>
        <set name="conversationScope.workflowId"
             value="flowScope.orderId + '-conversation'"/>
        <set name="conversationScope.status" value="'shared'"/>
        <set name="conversationScope.audit" value="new java.util.ArrayList()"/>
    </on-start>

    <view-state id="edit">
        <transition on="next" to="review"/>
        <transition on="address" to="chooseAddress"/>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <view-state id="review">
        <transition on="back" to="edit"/>
        <transition on="address" to="chooseAddress"/>
        <transition on="confirm" to="completed"/>
    </view-state>

    <subflow-state id="chooseAddress" subflow="address">
        <input name="orderId" value="flowScope.orderId"/>
        <transition on="saved" to="review">
            <set name="flowScope.draft['addressId']"
                 value="currentEvent.attributes.addressId"/>
        </transition>
        <transition on="cancelled" to="edit"/>
    </subflow-state>

    <end-state id="completed">
        <output name="orderId" value="flowScope.orderId"/>
        <output name="quantity" value="flowScope.draft['quantity']"/>
        <output name="workflowId" value="conversationScope.workflowId"/>
    </end-state>

    <end-state id="cancelled"/>
</flow>
```

Initialization actions live solely in `on-start`, so returning to `edit` via `back` does not intentionally recreate the draft. The fixture does not yet perform payment, order persistence, or required-address checks; it is a model for testing data scopes.

### Subflow: address-flow.xml

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="orderId" value="flowScope.orderId" required="true"/>

    <on-start>
        <set name="flowScope.status" value="'child'"/>
        <set name="flowScope.childOnly" value="'temporary-address-data'"/>
        <set name="flowScope.selectedAddress" value="'ADDR-01'"/>
        <evaluate expression="conversationScope.audit.add('address-opened')"/>
    </on-start>

    <view-state id="editAddress">
        <transition on="save" to="saved">
            <evaluate expression="conversationScope.audit.add('address-saved')"/>
        </transition>
        <transition on="cancel" to="cancelled"/>
    </view-state>

    <end-state id="saved">
        <output name="addressId" value="flowScope.selectedAddress"/>
    </end-state>

    <end-state id="cancelled"/>
</flow>
```

The three keys—parent `flowScope.status`, child `flowScope.status`, and `conversationScope.status`—share the same short name yet represent three distinct values. They help tests catch reading from the wrong scope.

The subflow returns output on termination; the parent reads that output in the outcome transition. In this fixture, `addressId` does not appear in the draft automatically just because the subflow has a similarly named variable: the `saved` transition must perform the assignment explicitly.

## 4. Setting Up the Test Suite to Run Both Flows

Use `AbstractFlowExecutionTests` to control the returned flow definition directly. The registry loads both parent and child XMLs, letting the example test the real subflow lifecycle inside the engine instead of replacing the subflow with a fake outcome.

Skeleton of `CheckoutScopeTests.java`:

```java
package example.webflow;

import java.util.List;
import java.util.Map;

import org.springframework.context.support.StaticApplicationContext;
import org.springframework.webflow.config.FlowDefinitionRegistryBuilder;
import org.springframework.webflow.core.collection.LocalAttributeMap;
import org.springframework.webflow.core.collection.MutableAttributeMap;
import org.springframework.webflow.definition.FlowDefinition;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.execution.FlowExecution;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.TestFlowBuilderServicesFactory;
import org.springframework.webflow.test.execution.AbstractFlowExecutionTests;

public class CheckoutScopeTests extends AbstractFlowExecutionTests {

    private StaticApplicationContext applicationContext;
    private FlowDefinitionRegistry registry;

    @Override
    protected void setUp() throws Exception {
        super.setUp();
        applicationContext = new StaticApplicationContext();
        applicationContext.refresh();
        registry = new FlowDefinitionRegistryBuilder(
                applicationContext,
                TestFlowBuilderServicesFactory.getServices())
                .addFlowLocation("classpath:flows/checkout-flow.xml", "checkout")
                .addFlowLocation("classpath:flows/address-flow.xml", "address")
                .build();
    }

    @Override
    protected void tearDown() throws Exception {
        try {
            if (applicationContext != null) {
                applicationContext.close();
            }
        } finally {
            super.tearDown();
        }
    }

    @Override
    protected FlowDefinition getFlowDefinition() {
        return registry.getFlowDefinition("checkout");
    }

    private void startCheckout(String orderId) {
        LocalAttributeMap<Object> input = new LocalAttributeMap<>();
        input.put("orderId", orderId);
        startFlow(input, new MockExternalContext());
    }

    private void signal(String eventId) {
        MockExternalContext context = new MockExternalContext();
        context.setEventId(eventId);
        resumeFlow(context);
    }

    @SuppressWarnings("unchecked")
    private Map<String, Object> draft() {
        Object value = getFlowScope().get("draft");
        assertTrue("draft must be a Map in the parent flow's scope",
                value instanceof Map);
        return (Map<String, Object>) value;
    }

    @SuppressWarnings("unchecked")
    private List<String> audit() {
        Object value = getConversationScope().get("audit");
        assertTrue("audit must be a List in conversationScope",
                value instanceof List);
        return (List<String>) value;
    }

    // Add the test methods from the following sections to this class.
}
```

`FlowDefinitionRegistryBuilder` registers XML paths with explicit IDs and accepts `FlowBuilderServices` for building flows. [FlowDefinitionRegistryBuilder API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/config/FlowDefinitionRegistryBuilder.html)

`TestFlowBuilderServicesFactory` prepares services for the test environment, including the mock view factory. [TestFlowBuilderServicesFactory 3.0.1 Source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/test/TestFlowBuilderServicesFactory.java)

Keep this limitation in mind: the mock view in this version reads events without performing a full MVC form binding/validation cycle like a real page. Thus, mutating maps in the tests below sets up data prior to an event; it does not prove request parameters bound properly. [Mock View 3.0.1 Source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/test/MockViewFactoryCreator.java)

To run this hands-on, you need the corresponding Web Flow dependency, compatible Spring dependencies, and JUnit supporting `TestCase`. Both XMLs sit in test resources so they can be read from the classpath. No JSPs are needed for this mock-view fixture.

## 5. Verifying Data at Startup and Across Multiple Steps

### 5.1. Inputs and Initialization Must Be Verified via startFlow

Add the following method to the test class:

```java
public void testStartInitializesBothScopes() {
    startCheckout("ORDER-01");

    assertActiveFlowEquals("checkout");
    assertCurrentStateEquals("edit");
    assertEquals("ORDER-01", getFlowScope().get("orderId"));
    assertEquals(Integer.valueOf(1), draft().get("quantity"));
    assertEquals("parent", getFlowScope().get("status"));
    assertEquals("keep-parent-data", getFlowScope().get("parentOnly"));
    assertEquals("ORDER-01-conversation",
            getConversationScope().get("workflowId"));
    assertEquals("shared", getConversationScope().get("status"));
    assertTrue(audit().isEmpty());
    assertFalse(getFlowScope().contains("audit"));
    assertFalse(getConversationScope().contains("draft"));
}
```

The test starts from flow input to verify mapping and `on-start`. If you manually insert `draft` and `workflowId` into scopes before asserting, the test will miss when the flow forgets to initialize them.

`Integer.valueOf(1)` also clarifies the expected type. String `"1"` and integer `1` may render identically in a UI, yet behave differently in arithmetic or service calls.

### 5.2. Moving Forward and Back Does Not Lose the Draft

```java
public void testDraftSurvivesNextAndBack() {
    startCheckout("ORDER-01");
    draft().put("quantity", 3);

    signal("next");

    assertActiveFlowEquals("checkout");
    assertCurrentStateEquals("review");
    assertEquals(Integer.valueOf(3), draft().get("quantity"));
    assertEquals("ORDER-01-conversation",
            getConversationScope().get("workflowId"));

    signal("back");

    assertCurrentStateEquals("edit");
    assertEquals(Integer.valueOf(3), draft().get("quantity"));
    assertEquals("keep-parent-data", getFlowScope().get("parentOnly"));
    assertTrue(audit().isEmpty());
}
```

Here, `3` is data already present in the model before processing the event. This test catches bugs that reset `draft` inside `edit`'s `on-entry`, because after `back`, the quantity would revert to `1`.

This `back` event is a business transition of the flow. It does not simulate the browser Back button or reloading an old execution snapshot.

## 6. Testing Boundaries Between Parent, Subflow, and Conversation

### 6.1. Child Has Its Own Flow Scope While Sharing the Conversation

```java
public void testSubflowHasOwnScopeAndMapsOutputBack() {
    startCheckout("ORDER-01");
    draft().put("quantity", 3);
    MutableAttributeMap<Object> parentScope = getFlowScope();
    MutableAttributeMap<Object> conversation = getConversationScope();

    signal("address");

    assertActiveFlowEquals("address");
    assertCurrentStateEquals("editAddress");
    assertNotSame(parentScope, getFlowScope());
    assertEquals("ORDER-01", getFlowScope().get("orderId"));
    assertEquals("child", getFlowScope().get("status"));
    assertEquals("parent", parentScope.get("status"));
    assertFalse(getFlowScope().contains("parentOnly"));
    assertFalse(getFlowScope().contains("draft"));
    assertSame(conversation, getConversationScope());
    assertEquals("shared", getConversationScope().get("status"));
    assertEquals(List.of("address-opened"), audit());

    getFlowScope().put("selectedAddress", "ADDR-02");
    signal("save");

    assertActiveFlowEquals("checkout");
    assertCurrentStateEquals("review");
    assertSame(parentScope, getFlowScope());
    assertEquals("parent", getFlowScope().get("status"));
    assertEquals(Integer.valueOf(3), draft().get("quantity"));
    assertEquals("ADDR-02", draft().get("addressId"));
    assertFalse(getFlowScope().contains("childOnly"));
    assertFalse(getFlowScope().contains("selectedAddress"));
    assertEquals(List.of("address-opened", "address-saved"), audit());
}
```

In `AbstractFlowExecutionTests`, `getFlowScope()` accesses `getActiveSession().getScope()`, while `getConversationScope()` accesses the execution's map. That is why you must assert the active flow before interpreting retrieved data. [Scope Accessor Source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.java)

`assertSame` in this example has a narrow meaning: the same execution running in memory without passing through save/restore. Do not treat Java object identity preservation as a hard contract across serialization; in that scenario, verify the required content and data relationships.

### 6.2. Cancelling a Subflow Does Not Automatically Undo the Conversation

```java
public void testCancelDoesNotCopyChildSelectionIntoParent() {
    startCheckout("ORDER-01");
    draft().put("quantity", 4);

    signal("address");
    getFlowScope().put("selectedAddress", "ADDR-99");
    signal("cancel");

    assertActiveFlowEquals("checkout");
    assertCurrentStateEquals("edit");
    assertEquals(Integer.valueOf(4), draft().get("quantity"));
    assertFalse(draft().containsKey("addressId"));
    assertFalse(getFlowScope().contains("childOnly"));
    assertEquals(List.of("address-opened"), audit());
}
```

The fixture only copies the address on the `saved` transition; the `cancelled` branch does not copy it. However, the `address-opened` trace added to conversation scope when the child started remains. Ending a subflow does not roll back changes to shared data.

If business rules require cancellation to undo a change, model it explicitly: keep edits in child scope and apply them only on save, or implement an appropriate compensation policy. Tests must reflect the chosen policy.

### 6.3. Re-Entering a Subflow Must Create Fresh Local Data

```java
public void testReenteringSubflowDoesNotReuseOldLocalData() {
    startCheckout("ORDER-01");

    signal("address");
    getFlowScope().put("scratch", "from-first-visit");
    getFlowScope().put("selectedAddress", "ADDR-02");
    signal("save");

    signal("address");

    assertActiveFlowEquals("address");
    assertCurrentStateEquals("editAddress");
    assertFalse(getFlowScope().contains("scratch"));
    assertEquals("ADDR-01", getFlowScope().get("selectedAddress"));
    assertEquals(List.of("address-opened", "address-saved", "address-opened"),
            audit());
}
```

Defaulting to `ADDR-01` on the second entry is the fixture's behavior. A real application might intentionally pass the saved address back as an input; then expectations should match that contract. What must be verified is that unpassed/uninitialized data does not leak from the prior invocation's flow scope.

## 7. Testing Independent Executions and Output Data on Completion

### 7.1. Two Executions Must Not Share Mutable Collections

```java
public void testIndependentExecutionsDoNotShareMutableData() {
    startCheckout("ORDER-A");
    FlowExecution executionA = getFlowExecution();
    Map<String, Object> draftA = draft();
    List<String> auditA = audit();
    MutableAttributeMap<Object> conversationA = getConversationScope();
    draftA.put("quantity", 7);

    startCheckout("ORDER-B");
    FlowExecution executionB = getFlowExecution();
    Map<String, Object> draftB = draft();
    List<String> auditB = audit();

    assertNotSame(executionA, executionB);
    assertNotSame(draftA, draftB);
    assertNotSame(auditA, auditB);
    assertNotSame(conversationA, getConversationScope());
    assertEquals(Integer.valueOf(1), draftB.get("quantity"));
    assertEquals("ORDER-B-conversation",
            getConversationScope().get("workflowId"));
    assertTrue(auditB.isEmpty());

    updateFlowExecution(executionA);
    signal("address");

    assertActiveFlowEquals("address");
    assertEquals("ORDER-A", getFlowScope().get("orderId"));
    assertEquals(List.of("address-opened"), auditA);
    assertTrue(auditB.isEmpty());
    assertEquals(Integer.valueOf(1), draftB.get("quantity"));
}
```

The test retains two executions created by the factory and switches the execution under inspection via `updateFlowExecution(...)`. It catches initializers returning the same shared map/list instance, such as a collection held in a `static` field or singleton service.

This does not yet simulate two browser tabs via an HTTP session, execution keys, or a repository. If you need to prove isolation at the web tier, add integration tests starting two flows within the same HTTP session, resuming each with its own key, and observing their respective data.

Nor do two tabs duplicating the exact same URL with an execution key automatically represent two independent executions. Tests must clearly state which case they verify.

### 7.2. When the Root Flow Ends, Verify Outcomes and Outputs

```java
public void testCompletionExposesExpectedOutput() {
    startCheckout("ORDER-01");
    draft().put("quantity", 5);
    signal("next");
    signal("confirm");

    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("completed");
    assertEquals("ORDER-01",
            getFlowExecutionOutcome().getOutput().get("orderId"));
    assertEquals(Integer.valueOf(5),
            getFlowExecutionOutcome().getOutput().get("quantity"));
    assertEquals("ORDER-01-conversation",
            getFlowExecutionOutcome().getOutput().get("workflowId"));
}
```

The outcome holds the result ID and output map of the finished execution. It is the proper place to check the data-return contract to the caller. [FlowExecutionOutcome API](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/execution/FlowExecutionOutcome.html)

Do not call `getFlowScope()` after root termination expecting to read the draft from an active session: there is no active flow session anymore. Nor assert that the conversation map in an old test variable must immediately have size 0. Ending the lifecycle does not imply every Java reference retained by the test is cleared of contents.

To verify the repository cleaned up the execution, test at the actual repository/executor layer. To verify business data was persisted, assert against the corresponding service or persistence layer. Neither is proved solely by `assertFlowExecutionEnded()`.

## 8. Test Patterns Prone to False Positives

### Skipping Startup with setCurrentState

`setCurrentState("review")` is useful when isolating event handling at `review`. However, it bypasses the `start(...)` sequence; do not use such a test to conclude that input mappers, `on-start`, or pre-review actions worked properly. [FlowExecutionImpl API on setCurrentState](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/impl/FlowExecutionImpl.html)

For instance, you can add an isolated test like this to the existing test class:

```java
public void testBackFromReviewWithExplicitPreconditions() {
    setCurrentState("review");
    Map<String, Object> preparedDraft = new java.util.LinkedHashMap<>();
    preparedDraft.put("quantity", 9);
    getFlowScope().put("draft", preparedDraft);

    signal("back");

    assertCurrentStateEquals("edit");
    assertEquals(Integer.valueOf(9), draft().get("quantity"));
}
```

The assigned data is a **test-constructed precondition**, not initialization output produced by the flow. Keep the startup test in section 5.1 separate so the input contract is never missed.

### Using Unscoped Lookups to Prove Data Lives in the Right Scope

In flow expressions, short names can search across multiple scopes. An expression `status` returning the expected string does not prove code used the right storage scope. When testing scope boundaries, explicitly read `flowScope.status` or `conversationScope.status`, and test cases sharing the same key name with different values.

### Confusing Separate Scopes with Deep Object Copies

Parent and child have two distinct flow-scope maps, yet they can reference the same object if input mapping passes a mutable DTO or map. Mapping must not be assumed to perform an automatic deep copy.

If the design passes the parent's `draft` directly to the child, calling setters in the child mutates parent data even before a save event fires. Consequently, a cancel branch would not necessarily leave the draft untouched.

To verify edit isolation, capture business values before entering the child, mutate the object inside the child, take the cancel branch, and compare again. If a separate draft is required, design an explicit copy and map results back only on success. For nested DTOs, check collections and nested objects too because a shallow copy still shares them.

### Keeping an Old Reference as the Expected Value

```java
Map<String, Object> expectedDraft = draft();
```

This variable points to the same map, so when code mutates the map, `expectedDraft` mutates along with it. To verify a field did not change, store immutable values such as quantity or order ID before the event. If you need a structural snapshot, create a copy deep enough for the data under test.

## 9. Adding Binding, Validation, and Recovery Tests at the Right Layer

The tests above verify engine data and inter-flow inputs/outputs. UI-driven errors require test suites using real MVC/binder/validator configurations or an appropriate integration layer.

| Additional scenario | What to observe |
| --- | --- |
| Submit valid quantity from form | Value converted to exact type in the app's DTO/map |
| Submit unconvertible quantity | Does not proceed improperly; binding error and proper data-retention policy |
| Business validation fails | Stays in right state; errors published; disallowed confirmation action not called |
| Edit data and retry | Only fields meant to change are updated; other data remains valid |
| Service call fails mid-journey | Recovery branch keeps or refreshes draft per policy |
| Resume with invalid key | Integration layer responds properly; never picks up another execution's draft |

Do not make a blanket assumption that failed validation leaves the entire model untouched. Binding may have updated certain fields before validation reported errors. Choose assertions according to the exact contract: which fields update, which remain, and which business operations have not run.

### Save/Restore and Serialization

Tests running continuously in memory can miss a non-serializable DTO or a property lost during restore. If the application persists snapshots/sessions, add a scenario:

1. Start the flow and populate meaningful data in both scopes.
2. Save the execution through the application's repository mechanism.
3. Restore the execution with a valid key in the next request.
4. Assert active flow, state, data types, and values.
5. Dispatch another event to prove restored data remains usable.

A standalone DTO serialization test only tests serializing that object graph. It does not replace round-trip testing of the flow execution alongside recovery configuration, definition registry, and repository.

Nor assume loading an old snapshot automatically reverts conversation scope to its old values. In the 3.0.1 `FlowExecutionImpl` implementation, conversation data is restored separately from the flow execution; execution serialization does not simply snapshot every scope into one combined copy. [FlowExecutionImpl 3.0.1 Source](https://raw.githubusercontent.com/spring-projects/spring-webflow/v3.0.1/spring-webflow/src/main/java/org/springframework/webflow/engine/impl/FlowExecutionImpl.java)

When backtracking is required, separately verify expectations for drafts in flow scope and shared data in conversation scope. Avoid assuming "going back a page" means "rolling back all changes."

## 10. Coverage Matrix and Diagnosing a Failing Test

| Behavior group | Primary check | Bugs it can catch |
| --- | --- | --- |
| Startup | Inputs, types, defaults, right scope | Missing mapper, forgotten initializer |
| View-state transitions | Data stays intact after next/back | Recreating draft at the wrong moment |
| Enter subflow | Active flow, child inputs, isolated map | Reading parent scope by mistake or missing input |
| Subflow save | Output applied properly to parent | Wrong output name, missing transition action |
| Subflow cancel | Unconfirmed data not applied | Accidental DTO sharing or wrong mapping |
| Re-enter subflow | No leftover temporary data from prior run | Using too broad a scope |
| Independent executions | No shared mutable maps/lists | Static field or singleton holding journey data |
| Root completion | Correct outcome and outputs | Missing or wrong return data for caller |
| Save/restore | Values and types survive round trip | Non-serializable object, missing restore config |

When a test fails, inspect in order: active flow, current state, scope, key presence, data type, and then value. For example, not finding `draft` while the active flow is `address` may be proper child-scope isolation; failing to find it after the parent returns to `review` points to a parent data-retention bug.

Practice exercise: implement the fixture, add each test to the same class, then temporarily move `draft`'s initializer from `on-start` to `edit`'s `on-entry`. Identify which test catches the draft being reset. Next, change one collection from a fresh instance to a shared object and observe the execution isolation test. Every change should have a clear data expectation, rather than merely checking that the flow reached a state with the right name.
