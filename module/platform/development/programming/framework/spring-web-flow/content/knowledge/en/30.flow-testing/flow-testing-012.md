# Loading Parent Flow Resources When Testing Inheritance

A registration flow might inherit initialization actions, cancel transitions, and error handling from a shared flow. When running inside the application, those resources are already registered so the flow works normally. However, a test that only loads the registration flow's XML can fail immediately while building the definition, even before processing the first event.

In the **Flow Testing** chapter of the `SPRING_WEB_FLOW` module, this lesson focuses on supplying parent flow resources to `AbstractXmlFlowExecutionTests`. The goal is to properly test inherited configurations across multi-step journeys while keeping navigation in states and transitions rather than rebuilding behavior in test code.

## 1. The Problem: Having a File on the Classpath Is Not Enough to Look Up the Parent Flow

Suppose the child flow's XML has:

```xml
<flow parent="common-lifecycle" start-state="enterDetails">
    <!-- Illustrative content; namespaces are declared in the full example below. -->
</flow>
```

The value `common-lifecycle` is the **ID of the parent flow model**, not a relative path to an XML file. The builder needs to look up the model with that ID to merge parent and child configurations.

Two distinct conditions must both be met:

1. The parent flow's XML resource exists and is readable.
2. That resource is registered under the exact ID in the model lookup registry used by the test.

Placing `common-lifecycle.xml` next to the child flow XML only organizes files. It does not mean every resource in the directory is automatically discovered by the test.

In `AbstractXmlFlowExecutionTests`, distinguish these extension points:

| Method | Role |
| --- | --- |
| `getResource(FlowDefinitionResourceFactory)` | Selects the primary flow resource under test |
| `getModelResources(FlowDefinitionResourceFactory)` | Supplies dependent model resources to build the primary flow, typically parent flows |
| `configureFlowBuilderContext(MockFlowBuilderContext)` | Registers stub/mock services and appropriate runtime dependencies |

`getModelResources(...)` returns `null` by default, assuming no inheritance. Tests involving inheritance must override this method. See the [AbstractXmlFlowExecutionTests API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html).

## 2. Understanding Where Inheritance Fits in Flow Building

Inheritance is resolved while constructing the flow model and converting that model into an executable definition. It is not a runtime call to a parent flow when the user clicks Next.

```mermaid
flowchart TD
    A[getResource: Child flow XML] --> C[Read child flow model]
    B[getModelResources: Parent flow XML] --> D[Register parent model by ID]
    C --> E[Look up parent and merge models]
    D --> E
    E --> F[Build complete child flow definition]
    F --> G[startFlow]
    G --> H[resumeFlow with event]
    I[configureFlowBuilderContext: service stub] --> F
```

`XmlFlowModelBuilder` takes an XML resource and can use a model locator to find parent models. `FlowModelRegistry` holds models by ID via holders that build models on demand. See [XmlFlowModelBuilder API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/model/builder/xml/XmlFlowModelBuilder.html) and [FlowModelRegistry API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/engine/model/registry/FlowModelRegistry.html).

From this mechanism, we can derive a clear test setup strategy:

- Run the child flow after supplying all parent models.
- Keep the real parent configuration if the goal is to test inheritance.
- Replace external services with stubs/mocks to control side effects.
- Assert behavior that only exists in the parent, in addition to asserting that the child flow starts.

Never copy parent transitions into a test-only child XML. That can produce a green test even when actual parent lookup or merging is broken.

## 3. Complete Example: Registration Flow Inheriting a Common Lifecycle

The paths and Java/XML files below represent an example layout for learners to apply in a Spring Web Flow project. Testing focuses on execution; no servlet container or real JSP rendering is needed yet.

```text
src/main/resources/flows/
├── common/
│   └── common-lifecycle.xml
└── registration/
    └── registration.xml

src/test/java/example/flow/
└── RegistrationInheritanceTests.java
```

Behavior to test:

```text
Start registration
  -> parent initialization action
  -> child initialization action
  -> enterDetails --next--> review --submit--> done

From enterDetails or review:
  cancel -> cancelled, via global transition from parent
```

### 3.1. Parent Flow: Shared Initialization and Cancellation

Contents of `flows/common/common-lifecycle.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      abstract="true">

    <on-start>
        <set name="flowScope.startTrace" value="'parent'"/>
        <evaluate expression="auditService.recordStart()"/>
    </on-start>

    <end-state id="cancelled"/>

    <global-transitions>
        <transition on="cancel" to="cancelled"/>
    </global-transitions>
</flow>
```

This parent flow serves solely as shared configuration. `abstract="true"` indicates it is not meant to be launched directly. Even so, the child flow's test still needs to read the parent's model; abstract does not mean ignoring that resource.

### 3.2. Child Flow: Keeping Its Own Navigation

Contents of `flows/registration/registration.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      parent="common-lifecycle"
      start-state="enterDetails">

    <on-start>
        <set name="flowScope.startTrace"
             value="flowScope.startTrace + ',child'"/>
    </on-start>

    <view-state id="enterDetails"
                view="/WEB-INF/views/registration/details.jsp">
        <transition on="next" to="review"/>
    </view-state>

    <view-state id="review"
                view="/WEB-INF/views/registration/review.jsp">
        <transition on="submit" to="done"/>
    </view-state>

    <end-state id="done"/>
</flow>
```

The child flow does not redeclare `cancelled` or the `cancel` transition. Therefore, the cancellation tests below verify configuration inherited from the parent.

`start-state="enterDetails"` establishes a clear entry point even after the merged model gains additional states. `startTrace` is a trace attribute for the test example: after startup, its expected value is `parent,child`.

Flow inheritance is configuration merging, not method overriding as in Java. The initialization actions in the example merge so the parent runs before the child. You can inspect how `onStartActions`, states, and global transitions merge in [FlowModel source](https://raw.githubusercontent.com/spring-projects/spring-webflow/main/spring-webflow/src/main/java/org/springframework/webflow/engine/model/FlowModel.java).

## 4. Loading the Parent Flow with getModelResources

The Java example uses classpath resources and assigns explicit IDs. This ensures filenames and directory layout do not implicitly dictate `parent` values.

```java
package example.flow;

import org.springframework.webflow.config.FlowDefinitionResource;
import org.springframework.webflow.config.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockExternalContext;
import org.springframework.webflow.test.MockFlowBuilderContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class RegistrationInheritanceTests
        extends AbstractXmlFlowExecutionTests {

    private final AuditServiceStub auditService = new AuditServiceStub();

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {

        return resourceFactory.createResource(
                "classpath:/flows/registration/registration.xml",
                null,
                "registration");
    }

    @Override
    protected FlowDefinitionResource[] getModelResources(
            FlowDefinitionResourceFactory resourceFactory) {

        return new FlowDefinitionResource[] {
            resourceFactory.createResource(
                    "classpath:/flows/common/common-lifecycle.xml",
                    null,
                    "common-lifecycle")
        };
    }

    @Override
    protected void configureFlowBuilderContext(
            MockFlowBuilderContext builderContext) {

        builderContext.registerBean("auditService", auditService);
    }

    public void testStartMergesParentAndChildInitialization() {
        startFlow(new MockExternalContext());

        assertCurrentStateEquals("enterDetails");
        assertEquals("parent,child", getRequiredFlowAttribute("startTrace"));
        assertEquals(1, auditService.startCalls);
    }

    public void testInheritedCancelFromDetails() {
        startFlow(new MockExternalContext());

        signal("cancel");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("cancelled");
    }

    public void testInheritedCancelFromReview() {
        startFlow(new MockExternalContext());
        signal("next");
        assertCurrentStateEquals("review");

        signal("cancel");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("cancelled");
        assertEquals(1, auditService.startCalls);
    }

    public void testChildTransitionsRemainAvailable() {
        startFlow(new MockExternalContext());
        signal("next");
        assertCurrentStateEquals("review");

        signal("submit");

        assertFlowExecutionEnded();
        assertFlowExecutionOutcomeEquals("done");
    }

    private void signal(String eventId) {
        MockExternalContext context = new MockExternalContext();
        context.setEventId(eventId);
        resumeFlow(context);
    }

    public static final class AuditServiceStub {
        private int startCalls;

        public void recordStart() {
            startCalls++;
        }
    }
}
```

Three key wiring points in the example:

1. `getResource(...)` returns the **child flow**, not the parent flow.
2. `getModelResources(...)` returns the parent model with the exact ID `common-lifecycle`.
3. `configureFlowBuilderContext(...)` registers the `auditService` bean invoked by the inherited action.

The `createResource(path, attributes, flowId)` overload lets you specify an explicit ID, where `null` in the example means no extra metadata attributes are provided. The resource factory and resource classes live in package `org.springframework.webflow.config`. See the [FlowDefinitionResourceFactory API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/config/FlowDefinitionResourceFactory.html).

`MockFlowBuilderContext.registerBean(...)` is where you register stubs/mocks for services called by the flow, including actions declared in the parent. See the [MockFlowBuilderContext API](https://docs.spring.io/spring-webflow/docs/current/api/org/springframework/webflow/test/MockFlowBuilderContext.html).

The `public void test...()` methods fit the `junit.framework.TestCase` foundation of this test class. If the project runs on JUnit Platform, provide a runner/engine supporting that test style; having Jupiter alone does not mean these methods will be discovered. Before evaluating results, verify the count of tests actually executed.

## 5. Resource IDs Must Match the Parent Reference, Not Just the Filename

A common mistake is registering the parent flow under ID `common-lifecycle` in production, while the test loads the right XML yet lets the factory derive a different ID.

For our example, the mapping contract is:

| Element | Value |
| --- | --- |
| Child flow resource | `classpath:/flows/registration/registration.xml` |
| Child flow ID in test | `registration` |
| `parent` value in child XML | `common-lifecycle` |
| Parent flow resource | `classpath:/flows/common/common-lifecycle.xml` |
| Parent model ID in test | `common-lifecycle` |

The ID does not have to match the filename. For example, the file could be renamed to `lifecycle-template.xml` and `parent="common-lifecycle"` would still be valid, provided both the test and application configuration continue registering that ID properly.

When using `createFileResource(...)` or `createClassPathResource(...)`, the factory uses its own rules to derive an ID from the resource. Do not guess the ID from the filename alone when base paths or different registration conventions exist. Explicitly specifying the ID is a clear choice for tests that need to mirror logical names in the application.

The [FlowDefinitionResourceFactory](https://raw.githubusercontent.com/spring-projects/spring-webflow/main/spring-webflow/src/main/java/org/springframework/webflow/config/FlowDefinitionResourceFactory.java) source shows the separation between locating a resource and determining its ID. When applying this, check the API for your project's exact Web Flow version.

### Choosing Classpath or Filesystem?

- Use `classpath:/...` when resources are placed on the main/test runtime classpath. This is less sensitive to working directories.
- Use the filesystem when flows live in `src/main/webapp` and the test intentionally reads directly from the source tree.
- If using relative filesystem paths, verify the test working directory in both the IDE and CI; running from different module roots can yield different results.

The paths in the example are not a recommendation to copy production XML into `src/test/resources`. If real XML is already usable on the classpath, load that exact resource to prevent two configuration copies from drifting apart.

## 6. State-Level Inheritance Also Requires Parent Model Resources

The absence of `parent` on `<flow>` does not guarantee a flow has no parent model dependency. A state can also inherit from a state in another flow:

```xml
<view-state id="review" parent="common-views#baseReview">
    <!-- ... -->
</view-state>
```

The syntax `common-views#baseReview` consists of the flow model ID and the state ID. Both states participating in inheritance must be of the same type. State-level inheritance only merges the specified state's configuration; it does not import the entire flow containing that state into the child flow. See [Flow Inheritance in the Spring Web Flow guide](https://docs.spring.io/spring-webflow/docs/current/reference/index.html#flow-inheritance).

### 6.1. Resource Containing the Template State

Add illustrative resource `flows/common/common-views.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      abstract="true">

    <view-state id="baseReview"
                view="/WEB-INF/views/registration/review.jsp">
        <on-entry>
            <set name="flowScope.reviewPolicy" value="'shared-review'"/>
        </on-entry>
        <transition on="back" to="enterDetails"/>
    </view-state>
</flow>
```

`enterDetails` is a target state that will exist in the child flow after building. This template resource is used as a model for merging, not launched standalone to test the registration journey.

In `registration.xml`, replace just the `review` state with:

```xml
<view-state id="review"
            parent="common-views#baseReview"
            view="/WEB-INF/views/registration/review.jsp">
    <transition on="submit" to="done"/>
</view-state>
```

The child flow still keeps `parent="common-lifecycle"` at the flow level. Thus it has two inherited configuration sources: lifecycle from `common-lifecycle` and the template state from `common-views`.

### 6.2. Loading Both Models

Replace the body of `getModelResources(...)` in the test with:

```java
return new FlowDefinitionResource[] {
    resourceFactory.createResource(
            "classpath:/flows/common/common-lifecycle.xml",
            null, "common-lifecycle"),
    resourceFactory.createResource(
            "classpath:/flows/common/common-views.xml",
            null, "common-views")
};
```

Add this method to the same test class:

```java
public void testReviewInheritsEntryActionAndBackTransition() {
    startFlow(new MockExternalContext());
    signal("next");

    assertCurrentStateEquals("review");
    assertEquals("shared-review", getRequiredFlowAttribute("reviewPolicy"));

    signal("back");

    assertCurrentStateEquals("enterDetails");
}
```

The `reviewPolicy` assertion proves the parent state's action was merged in. The `back` event proves the parent state's transition took effect. Asserting only `assertCurrentStateEquals("review")` would be weaker because the child flow already had that state.

If the template state depends on beans, variables, or other target states, the merged flow must satisfy those dependencies. Do not assume flow-level declarations in `common-views` are inherited just because one state references `baseReview`.

## 7. Load the Entire Parent Chain, Not Just the Immediate Parent

In large projects, a parent flow may itself inherit from another flow:

```text
registration
  ├── parent: common-lifecycle
  │     └── parent: base-context
  └── review.parent: common-views#baseReview
```

With this graph, the resources required by `getModelResources(...)` include:

```java
return new FlowDefinitionResource[] {
    resourceFactory.createResource(
            "classpath:/flows/common/base-context.xml",
            null, "base-context"),
    resourceFactory.createResource(
            "classpath:/flows/common/common-lifecycle.xml",
            null, "common-lifecycle"),
    resourceFactory.createResource(
            "classpath:/flows/common/common-views.xml",
            null, "common-views")
};
```

This is a variant when `base-context.xml` exists and `common-lifecycle.xml` declares that parent; there is no need to add such a fictional resource to the basic example in sections 3–4.

The principle is to follow every `parent` reference, at both flow and state levels, until no unprovided model dependencies remain. Placing foundational resources first helps readers understand the structure, though it does not substitute for registering the exact IDs and complete graph.

In the standard test class, dependent models are registered into the registry before building the primary flow. You can inspect this mechanism in [AbstractXmlFlowExecutionTests source](https://raw.githubusercontent.com/spring-projects/spring-webflow/main/spring-webflow/src/main/java/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.java).

Problems to watch for when assembling the list:

- Missing ancestor: the immediate parent is found, but that parent's own parent model cannot be built.
- Duplicate IDs: two different resources share the same logical name, making lookup ambiguous.
- Cyclic inheritance: A depends on B and B depends on A; adding more resources will not fix this design.
- Overly broad scanning: accidentally loading unrelated models or two versions of the same template.

If a flow has multiple flow-level parents, e.g., `parent="common-lifecycle,common-errors"`, merge order is determined by the `parent` list in XML. Never try to alter XML merge behavior by reordering the `getModelResources(...)` array.

## 8. Separating Three Dependency Groups: Parent Models, Services, and Subflows

These three groups may appear together yet are served at different points:

| Dependency | Example | How supplied in tests |
| --- | --- | --- |
| Parent model for inheritance | `parent="common-lifecycle"` | `getModelResources(...)` |
| Model holding parent state | `parent="common-views#baseReview"` | `getModelResources(...)` |
| Service called by expression | `auditService.recordStart()` | `configureFlowBuilderContext(...)`, register matching stub/mock |
| Flow called as subflow | `<subflow-state subflow="verifyIdentity">` | Register real or stub subflow definition in test flow definition registry/context |

Registering a service bean does not make a parent model appear. Conversely, loading a parent XML does not automatically create external services referenced by that XML.

Nor can you substitute loading a parent model by registering an empty `Flow` as when mocking a subflow. Inheritance needs model configurations to merge before execution runs; subflows need callable definitions during execution.

If the parent contains `<bean-import>`, the imported bean resource remains a separate dependency. Know where it is loaded and whether any definition conflicts with a test stub. `registerMockFlowBeans(...)` is an extension point for flow-local beans, but use it only when aligned with how the flow declares beans; do not mask every missing bean error by booting the entire application context.

A useful testing boundary is **real child XML + real parent models + controlled service stubs**. That way, tests verify shared orchestration configuration without calling network services or databases just to prove a transition was inherited.

## 9. Assertions Must Prove Inherited Behavior

An inheritance test should answer: if an important parent configuration were deleted or broken, which assertion would fail?

| Inherited contract | Appropriate assertion |
| --- | --- |
| Model/scope initialization | Required value is present after `startFlow(...)` |
| Parent action runs before child action | Data or trace reflects expected order |
| Global cancel transition | Event from relevant states leads execution to expected outcome |
| Parent state action | Observable effect after genuinely entering the child state |
| Parent state transition | Event declared only in parent routes to exact target state |
| Inherited exception handler | Service stub throws specific error, flow enters right recovery branch |
| Child flow keeps its own navigation | Local events still route to expected states/outcomes after merge |

### 9.1. Use startFlow When Testing Initialization

`setCurrentState(...)` is useful for isolating a single transition, yet it does not replace running the full startup path. If the contract under test is an `<on-start>` action from the parent, call `startFlow(...)` and assert the result afterward.

Similarly, to test an inherited `<on-entry>`, enter the state via a real transition. Forcing the current state can skip the very action sequence the test is meant to prove. Startup, resume, and state-forcing APIs serve distinct purposes, as seen in [AbstractFlowExecutionTests source](https://raw.githubusercontent.com/spring-projects/spring-webflow/main/spring-webflow/src/main/java/org/springframework/webflow/test/execution/AbstractFlowExecutionTests.java).

### 9.2. Check Active State and End Results at the Right Time

While the flow is at a view-state, assert the current state and required scopes. Once the flow ends, check `assertFlowExecutionEnded()` and the outcome. Avoid reading active flow scope as if execution were still paused at a view-state after an end-state.

In the example, `auditService.startCalls` lives on the stub outside the execution, so it can still be inspected after the flow ends. Execution scopes and stub observation data have different lifecycles.

### 9.3. Do Not Mistake Successful Flow Building for Behavioral Verification

A test that only calls `getFlowDefinition()` proves the current set of resources can build a definition. It does not prove the `cancel` event selects the right transition, initialization actions run only once, or the child state still retains its `submit` branch.

You can keep a build-check test to catch configuration errors early, but critical inheritance contracts still need execution with events and meaningful assertions.

## 10. Diagnosing Errors by Phase

Do not lump every failure during `startFlow(...)` into "inheritance is broken." Building and starting have multiple stages; outer exceptions may wrap deeper root causes.

| Symptom | Likely cause to check | How to verify |
| --- | --- | --- |
| Cannot open parent XML | Wrong path, resource missing from classpath | Check resource location and test packaging/execution |
| Parent model not found | Missing `getModelResources(...)` or wrong ID | Match `parent` against ID passed to factory |
| Immediate parent present yet model still fails | Missing ancestor or another parent state | Trace the full `parent` graph |
| State not found in parent reference | Typo after `#` | Match state ID inside the exact parent model |
| State type mismatch during merge | Child and parent states have different types | Check view/action/decision/end-state on both sides |
| Bean not found when action runs | Parent expression has unregistered dependency | Register service stub with exact name and method signature |
| Target state not found | Inherited transition points to state absent in child flow | Inspect merged definition and inheritance scope |
| Initialization data differs from expected | Action merge or ordering caused unexpected side effect | Assert exact trace/values, inspect parent and child actions |
| Works in IDE, fails on CI path | Filesystem path depends on working directory | Standardize paths or use classpath resources |
| Build green yet zero tests run | Runner did not discover test style | Check test reports and active engine |

Diagnostic workflow:

1. Read the deepest root cause naming a resource, model ID, state ID, or bean.
2. Identify whether the failure occurred during resource loading, model lookup, merging, definition building, or action execution.
3. Fix the right dependency group before changing assertions or business logic.
4. Keep tests capable of failing when real dependencies are missing; never catch and ignore exceptions just to let tests proceed.

### Resource Paths in Parent Flows After Merging

A view template or bean import using a relative path might work next to the child flow yet break when used from another directory. After merging, path resolution may be relative to the child flow. The Web Flow guide recommends making resource paths in parent flows explicit according to the resolution mechanism in use.

The example used view paths starting with `/WEB-INF/...` to represent locations inside a web application. They are not OS absolute paths. Execution tests using mock views also do not prove real JSPs exist or render; that belongs to separate MVC/view integration tests.

## 11. Keeping Tests Independent While Reflecting Application Configuration

Certain habits make tests untrustworthy even while passing:

- Creating a copy of the parent flow in tests and forgetting to update it when the real XML changes.
- Copying inherited transitions directly into the child XML just to bypass lookup errors.
- Sharing a stateful or counting stub across tests without resetting it.
- Enabling definition caching while individual tests swap resources or dependencies, accidentally testing stale definitions.
- Scanning all resources with a wide wildcard so tests depend on unrelated flows.
- Testing only child events, with no assertions observing inherited parent behavior.

In our example, each test case gets its own stub and definition caching is off. When optimizing build times in large suites, enable caching only if cached definitions are stable and mocks/stubs carry no unwanted state across runs.

`AbstractExternalizedFlowExecutionTests` supports definition caching and disables it by default. Inspect [AbstractExternalizedFlowExecutionTests source](https://raw.githubusercontent.com/spring-projects/spring-webflow/main/spring-webflow/src/main/java/org/springframework/webflow/test/execution/AbstractExternalizedFlowExecutionTests.java) before altering this mechanism in a test class with multiple resource variants.

Also keep the proven scope clear:

| What this test can prove | Needs an additional test layer |
| --- | --- |
| Parent model is looked up and merged to build child flow | Production registry has the right IDs and packaged resources |
| Events route to inherited states/outcomes | UI buttons send the right request/event in Spring MVC |
| Initialization action calls the right stub | Real service works with database or external APIs |
| Scope holds data after actions | Snapshots/sessions preserve data across real HTTP requests |
| Simple event branches work | Real form binding, conversion, and validation |

The example declares no form model, so `next` is dispatched directly. When adding binding or validation to a real flow, prepare the corresponding model, request parameters, and dependent services; do not treat a passing event in a simplified example as proof that the form is fully tested.

## 12. Practice Exercise and Completion Criteria

### Context

A registration flow uses `common-lifecycle` for data initialization and journey cancellation. State `review` inherits from `common-views#baseReview`. In the deployed application, the flow works; a newly written test reports a missing parent model.

### Steps

1. List every flow-level and state-level `parent` reference; identify the corresponding resource and logical ID.
2. Put the registration flow in `getResource(...)`; put the real parent models in `getModelResources(...)`.
3. Register an `auditService` stub without calling any external audit system.
4. Run the startup path and assert `parent,child`, while verifying the audit action runs only once.
5. Send `cancel` from both `enterDetails` and `review`; assert execution ends with `cancelled`.
6. Send `next` then `back`; verify the parent state's entry action and transition apply.
7. Send `next` then `submit`; verify the child flow's local branch still ends with `done`.
8. In a deliberate experiment, remove one parent model to confirm the suite catches the build error, then restore the proper configuration.

### Self-Check Criteria

- Model IDs in tests match every `parent`, including the flow ID before `#`.
- If a parent has ancestors, the entire required chain has resources provided.
- Parent XMLs are supplied as models to merge, not launched instead of the child flow.
- Tests have assertions that fail if critical parent actions or transitions disappear.
- Service mocks/stubs are kept separate from parent model loading.
- The test runner actually executes the test methods and reports the expected count.
- Proven conclusions exclude MVC, rendering, sessions, or databases unless those were tested.

The core takeaway is supplying the right **resources + IDs + dependencies** to the flow-building process, then verifying inherited behavior through child flow execution. Doing so protects shared orchestration configuration and catches changes that break multi-step journeys.
