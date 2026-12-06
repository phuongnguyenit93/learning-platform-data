# Declaring XML Resources to Test in Spring Web Flow

When testing a multi-step web journey with **Spring Web Flow (SWF)**, the first question is not "how do I send the `next` event?" but **"which exact XML flow is the test suite loading?"**. A test might look completely reasonable yet actually exercise an outdated XML copy, a duplicate in `src/test/resources`, or another flow with the same name. In that case, a passing test does not guarantee the deployed definition works properly.

This lesson belongs to the **Flow Testing** chapter of the **SPRING_WEB_FLOW** module, where web journeys are modeled using **states, events, transitions, and subflows**, combined with **form binding, validation, scopes/sessions, Spring MVC**, and error recovery. The focus of this lesson is how to **declare XML flow definition resources** for the test harness, distinguish the filesystem from the classpath, declare parent flows when inheritance is used, prepare dependent beans/subflows, and verify that the test actually runs against the intended resource.

> **Scope:** API examples focus on the `AbstractXmlFlowExecutionTests` family in Spring Web Flow 2.x. This is a traditional test harness built on JUnit 3; class names and APIs must be verified against the project's specific Spring Web Flow version. This lesson does not assume every Spring Boot application auto-configures the SWF test harness.

## 1. What Is an XML Resource in Flow Testing?

A flow definition describes a journey: which states can be reached, which events trigger transitions, which actions must run, what data is created, and when the flow ends. In an XML-based project, this definition resides in a file, such as:

```text
src/main/webapp/WEB-INF/flows/registration/registration.xml
```

That XML file is **not** a URL entered by a user in the browser. It is the **input source for the flow builder to construct a flow definition**. The application's registry may register the flow under the ID `registration`, while the test harness can load the resource directly by file path.

During testing, distinguish these concepts:

| Artifact | Example | Meaning |
|---|---|---|
| **XML resource** | `.../registration.xml` | File containing state and transition configurations |
| **`FlowDefinitionResource`** | Result from `FlowDefinitionResourceFactory` | Resource descriptor used to build the flow definition in tests |
| **Flow ID** | `registration` | Logical identifier of the flow |
| **Execution** | A single run starting from `contact` | Holds state/scopes that change across events |
| **Execution key** | Opaque string issued by SWF | Used to resume execution at the web tier |
| **Parent flow resource** | `.../common.xml` | Supporting model when the definition under test inherits from another flow |

In a **flow execution test**, we typically start from a `FlowDefinitionResource` to build the flow and then simulate `startFlow()` and `signalEvent(...)`. HTTP testing starts from the URL/Spring MVC layer and additionally tests `FlowHandlerMapping`, sessions, execution keys, and view rendering. Both testing styles complement rather than replace each other.

```mermaid
flowchart TB
    F["File registration.xml"] --> R["FlowDefinitionResourceFactory"]
    R --> D["FlowDefinitionResource"]
    D --> B["XML Flow Builder"]
    B --> M["Flow definition: states, events, transitions"]
    M --> E["Flow execution test"]
    E --> S["startFlow()"]
    S --> T["signalEvent(next)"]
    T --> A["assertCurrentStateEquals(review)"]
```

If the arrow from the XML file to `FlowDefinitionResource` points to the wrong target, all downstream assertions may fail to check the resource you actually intended.

## 2. Sample Project and XML Flow Under Test

Suppose a system has a registration flow using two screens, `contact` and `review`. File layout:

```text
registration-app/
├── src/
│   ├── main/
│   │   ├── java/com/example/registration/
│   │   │   └── RegistrationDraft.java
│   │   └── webapp/WEB-INF/flows/registration/
│   │       └── registration.xml
│   └── test/
│       └── java/com/example/registration/
│           └── RegistrationFlowXmlTests.java
└── pom.xml or build.gradle
```

Sample contents of `registration.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="draft"
         class="com.example.registration.RegistrationDraft"/>

    <view-state id="contact"
                view="registration/contact"
                model="draft">
        <transition on="next" to="review"/>
        <transition on="cancel" to="cancelled"
                    bind="false" validate="false"/>
    </view-state>

    <view-state id="review"
                view="registration/review"
                model="draft">
        <transition on="back" to="contact"
                    bind="false" validate="false"/>
        <transition on="confirm" to="completed"
                    bind="false" validate="false"/>
    </view-state>

    <end-state id="completed"/>
    <end-state id="cancelled"/>
</flow>
```

The `RegistrationDraft` class must exist and be instantiable as declared by `<var>`. You can use a minimal JavaBean with a no-arg constructor, `fullName` and `email` fields, and getters/setters. If using an execution repository with serialization, design flow-scope data to be compatible with snapshot/session persistence.

This is a **simple flow for observing XML loading**, not yet a form with full validation and persistence. After verifying the resource loads properly, you can add test cases for binding, validation, actions, subflows, and error handling.

## 3. Declaring Resources with AbstractXmlFlowExecutionTests

In Spring Web Flow 2.x, `org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests` lets you test a flow definition written in XML. The most important extension point is:

```java
protected FlowDefinitionResource getResource(
        FlowDefinitionResourceFactory resourceFactory)
```

You **override** this method to specify the XML file to build into a flow. A filesystem-based test version:

```java
package com.example.registration;

import org.springframework.webflow.config.FlowDefinitionResource;
import org.springframework.webflow.config.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class RegistrationFlowXmlTests
        extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {

        return resourceFactory.createFileResource(
            "src/main/webapp/WEB-INF/flows/registration/registration.xml"
        );
    }

    public void testFlowStartsAtContact() {
        startFlow();
        assertCurrentStateEquals("contact");
        assertNotNull(getFlowScope().get("draft"));
    }

    public void testNextOpensReview() {
        startFlow();

        signalEvent("next");

        assertCurrentStateEquals("review");
    }
}
```

Read the code in order:

1. `AbstractXmlFlowExecutionTests` is the harness capable of building flows from XML.
2. `getResource(...)` selects the **primary XML resource** for the test.
3. `FlowDefinitionResourceFactory` creates the resource descriptor instead of passing a raw path string into `startFlow()`.
4. `startFlow()` starts an execution of the newly built flow.
5. `assertCurrentStateEquals("contact")` and `assertCurrentStateEquals("review")` assert the state according to the loaded configuration.

This class is based on **JUnit 3-style `TestCase`**, so the example uses public methods `testFlowStartsAtContact()` and `testNextOpensReview()`. Do not simply add JUnit Jupiter's `@Test` and expect the default JUnit 5 runner to recognize every base-class method. When using a different test framework, configure a compatible adapter/engine or integration approach.

### Why Override getResource Instead of Reading the File Manually?

The SWF test harness needs to do much more than `Files.readString(...)`: parse XML, apply parser/builder settings, resolve related resources, and construct an executable flow definition object. `getResource(...)` places the path directly into the harness's **flow-building lifecycle**, allowing `startFlow()` and helper methods to operate on that definition.

Reading the file with Java IO and checking `contains("<view-state")` only proves the text exists; it does not prove the flow definition builds and executes.

## 4. createFileResource: Paths on the Filesystem

This declaration commonly appears in the SWF reference documentation:

```java
@Override
protected FlowDefinitionResource getResource(
        FlowDefinitionResourceFactory factory) {

    return factory.createFileResource(
        "src/main/webapp/WEB-INF/flows/registration/registration.xml"
    );
}
```

`createFileResource(...)` takes a filesystem-style path, suitable when tests run **from the project module's root directory** and the file is directly accessible at that path.

### Advantages

- Tests **the exact XML the application packages** when the path points to the real source file.
- Avoids creating a separate XML copy in `src/test/resources` just for testing.
- Very explicit about the filename when reading tests or diagnosing missing-resource errors.

### Points to Watch Out For

- Relative paths resolve against the **test process's working directory**, not necessarily the Java class location.
- In multi-module projects, IDEs and CI runners may launch tests from different working directories.
- The file may exist in the source tree yet **not be packaged** into the artifact or reside in an equivalent path when the application actually runs.
- Windows paths with `\` or spaces need careful handling; prefer readable `/` paths where the framework and environment support them.

Do not "fix" file-not-found errors with an absolute path from a personal machine, as builds on other machines will break. Prefer a well-defined project layout and test working directory, or use the classpath if resources are packaged accordingly.

### Distinguishing File Paths from Flow URLs

If a user accesses:

```text
http://localhost:8080/registration
```

that does not mean the test reads `registration.xml` over HTTP. This URL is determined by `FlowHandlerMapping` and the application's flow registry. Meanwhile, `getResource(...)` points to the **XML definition on the filesystem/classpath**.

These two concerns should be tested separately:

| Question | Test to use |
|---|---|
| Does the XML file build into a valid flow? | `AbstractXmlFlowExecutionTests` + `getResource` |
| Does `GET /registration` resolve the right flow? | Spring MVC/HTTP integration test |
| Does `POST next` use the right execution key/session? | HTTP integration test |
| Does `next` transition from `contact` to `review`? | Flow execution test |

A flow XML can be completely valid yet `/registration` can still return 404 if the application does not register `FlowHandlerMapping` or has incorrect URL mappings.

## 5. createClassPathResource: Resources Packaged on the Classpath

The other option is often suitable when the XML is placed on the test classpath:

```text
src/test/
├── java/com/example/registration/
│   └── RegistrationFlowXmlTests.java
└── resources/com/example/registration/
    └── registration.xml
```

In that case, you can declare:

```java
@Override
protected FlowDefinitionResource getResource(
        FlowDefinitionResourceFactory resourceFactory) {

    return resourceFactory.createClassPathResource(
        "registration.xml",
        getClass()
    );
}
```

With this approach, the resource name is resolved **relative to the package of the class** passed in. If the test class is in package `com.example.registration`, `registration.xml` must reside in the matching resource location on the classpath.

To specify a path from the classpath root, use a leading `/` with the anchor class, following the rules of `ClassPathResource` used by the factory:

```java
return resourceFactory.createClassPathResource(
    "/flows/registration/registration.xml",
    getClass()
);
```

This assumes `flows/registration/registration.xml` is packaged in `src/test/resources` or `src/main/resources` and is present on the test runtime classpath.

### Advantages of Classpath Resources

- Does not depend directly on the test runner's working directory.
- Compatible with many CI environments when build tools place resources on the test classpath properly.
- Well-suited for small XML fixtures, test-specific flows, and definitions under `src/main/resources`.

### Risk of Copies in Test Resources

Suppose the production XML lives under `src/main/webapp/WEB-INF/flows/registration/registration.xml`, but you **copy** it to `src/test/resources/com/example/registration/registration.xml`. When a developer updates the production XML and forgets to update the test copy, flow tests continue to PASS against the **stale version**.

Make a deliberate choice:

1. **Testing the production definition:** point directly to the deployed file or configure the build to expose the same resource on the test classpath.
2. **Testing an isolated fixture:** keep a dedicated XML in `src/test/resources`, but name and document the test clearly so it is not mistaken for proof about the production flow.
3. **Testing build-generated XML:** test the artifact only when that artifact is actually placed on the runtime classpath; do not guess the post-packaging location from source paths.

## 6. Comparing the Two Resource Declaration Approaches

| Criterion | `createFileResource(path)` | `createClassPathResource(path, clazz)` |
|---|---|---|
| Where is the resource? | File accessed from the filesystem | Resource accessed on the classpath |
| Relative path anchor | Process working directory | Class/package anchor or classpath root |
| Best suited for | XML under `src/main/webapp/WEB-INF`, source tree | XML under `src/main/resources` or `src/test/resources` |
| Sensitivity to CI working directory | Potentially high | Generally lower |
| Risk of testing a stale copy | Low if pointing to the real production file | Exists if copied separately and left out of sync |
| Requires an HTTP server? | No | No |
| Automatically creates `FlowHandlerMapping`? | No | No |

Both approaches **return a `FlowDefinitionResource`**; neither runs the flow directly nor guarantees the resource is valid until the builder attempts to construct the definition. After selecting the resource, write at least one test that calls `startFlow()` and asserts a state to genuinely exercise the loading process.

### Do Not Confuse XML Paths with Flow IDs

For example:

```java
factory.createFileResource(
    "src/main/webapp/WEB-INF/flows/registration/registration.xml"
);
```

**does not mean** the flow is registered under the ID `registration` in the web runtime. The factory may derive an ID from the path using its own convention, whereas the production `FlowDefinitionRegistry` might assign an explicit ID.

If the goal is to test the `/registration` URL and registry ID, write an integration test loading the application's registry/MVC configuration. If the goal is to test the XML's logic, testing the resource directly is appropriate.

## 7. getModelResources: Supplying Parent Definitions for Flow Inheritance

Large projects may declare flows that **inherit** common states or configurations from a parent flow. When testing an XML flow in isolation, the builder still needs to see the **parent flow model resources** if the child definition depends on them.

SWF provides the extension point:

```java
protected FlowDefinitionResource[] getModelResources(
        FlowDefinitionResourceFactory resourceFactory)
```

Example:

```java
@Override
protected FlowDefinitionResource[] getModelResources(
        FlowDefinitionResourceFactory factory) {

    return new FlowDefinitionResource[] {
        factory.createFileResource(
            "src/main/webapp/WEB-INF/flows/common/common.xml"
        )
    };
}
```

When both the flow under test and the parent flow are present:

```mermaid
flowchart TD
    CHILD["getResource(): registration.xml"] --> BUILDER["XML flow builder"]
    PARENT["getModelResources(): common.xml"] --> BUILDER
    BUILDER --> EXEC["Flow definition with inheritance"]
    EXEC --> TEST["startFlow() / signalEvent()"]
```

Distinguish the roles:

- `getResource(...)`: selects the **single primary XML flow** under test.
- `getModelResources(...)`: supplies **flow model resources** needed for inheritance during build time.
- `configureFlowBuilderContext(...)`: configures the builder context, mock beans, and test subflows.

`getModelResources` is **not** a place to list every XML file the application uses, nor is it equivalent to registering subflows. If the application merely invokes a subflow via `<subflow-state>`, handle the subflow dependency through the appropriate test flow registry/builder context—do not add the subflow to the model resources array just because its filename ends in `*.xml`.

### When Do You Not Need to Override getModelResources?

If the flow under test **does not inherit** from any flow model, leave the default behavior alone. Do not add an empty array or imaginary parent resource paths just because the project has multiple XML files. Every extra resource should have a clear reason and match the flow structure.

## 8. Registering Dependent Services When Building XML Flows

A flow may reference business beans:

```xml
<on-start>
    <evaluate expression="registrationService.newDraft()"
              result="flowScope.draft"/>
</on-start>
```

If a test loads this XML **without providing** `registrationService`, the flow may fail to build or start when the expression needs the bean. This is a **flow dependency** issue, not an XML path error.

With `AbstractXmlFlowExecutionTests`, you can register a stub via `MockFlowBuilderContext`:

```java
import org.springframework.webflow.test.MockFlowBuilderContext;

@Override
protected void configureFlowBuilderContext(
        MockFlowBuilderContext builderContext) {

    builderContext.registerBean(
        "registrationService",
        new StubRegistrationService()
    );
}
```

`StubRegistrationService` is a test double class defined by the project, exposing methods whose signatures match the flow's expressions. For the example to run completely, the stub's `newDraft()` must return a valid `RegistrationDraft`.

A complete test class for a flow that calls a service:

```java
package com.example.registration;

import org.springframework.webflow.config.FlowDefinitionResource;
import org.springframework.webflow.config.FlowDefinitionResourceFactory;
import org.springframework.webflow.test.MockFlowBuilderContext;
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;

public class RegistrationServiceFlowTests
        extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory factory) {

        return factory.createFileResource(
            "src/main/webapp/WEB-INF/flows/registration/registration.xml"
        );
    }

    @Override
    protected void configureFlowBuilderContext(
            MockFlowBuilderContext context) {

        context.registerBean(
            "registrationService",
            new StubRegistrationService()
        );
    }

    public void testStartWithDraftFromService() {
        startFlow();

        assertCurrentStateEquals("contact");
        assertNotNull(getFlowScope().get("draft"));
    }
}
```

**Note:** this combined snippet assumes `registration.xml` has been updated to initialize the draft via `registrationService.newDraft()` instead of `<var name="draft" .../>` from the minimal example in section 2. Do not use both initialization mechanisms for the same variable without a clear purpose, as one can easily overwrite the draft.

### Choosing the Right Test Double

- A stub can return fixed or newly created objects to test simple flows.
- A mock can verify invocation counts and arguments when actions run.
- A real service can be used in more complex integration tests, provided database/transactions and side effects are controlled.

Production dependencies are not needed in every flow test. The goal of an XML resource test is to prove **the flow definition builds and executes according to contract**; database and external system logic can be tested separately.

## 9. Subflow Dependencies Are Not Inherited Resources

Consider the XML:

```xml
<subflow-state id="verifyContact"
               subflow="contact-verification">
    <transition on="verified" to="review"/>
</subflow-state>
```

In this example:

- `verifyContact` is the **state ID** in the parent flow.
- `contact-verification` is the **flow ID** SWF needs to look up when starting the subflow.
- The subflow's XML filename may differ from that ID, depending on the registry.

If the test harness only loads `registration.xml` and the invoked subflow is not registered in the test context, transitioning into `verifyContact` can fail even though `startFlow()` at `contact` passes.

You must proactively **register test subflows** via `MockFlowBuilderContext`/`FlowDefinitionRegistry` according to your SWF version's API, or load the subflow definition into the test registry. SWF provides `registerSubflow(Flow)` in `MockFlowBuilderContext` to attach a constructed flow/stub; when needed, you can create a stub that returns the exact outcome the parent flow expects.

Do not confuse these three purposes:

| Purpose | Extension point / mechanism |
|---|---|
| Select the **primary** XML flow to test | `getResource(...)` |
| Load **parent** flow models for inheritance | `getModelResources(...)` |
| Provide **subflows** invoked at runtime | `MockFlowBuilderContext.registerSubflow(...)` or test registry |

If a subflow requires independent testing, give it a **dedicated test class** whose `getResource(...)` points to the subflow's own XML; parent flow tests only need to verify input, output, and transition contracts using a fake or real subflow depending on the goal.

## 10. Structuring Paths by Project Layout to Avoid CI Failures

A path may work in the author's IDE yet fail on another runner. Causes include different working directories, resources omitted from the test classpath, or artifacts missing the XML file.

### Multi-Module Layout

Example:

```text
workspace/
├── application-web/
│   ├── src/main/webapp/WEB-INF/flows/registration/registration.xml
│   └── src/test/java/.../RegistrationFlowXmlTests.java
└── application-core/
    └── src/main/java/...
```

If the test runner starts with `workspace/application-web` as its working directory, the filesystem path:

```text
src/main/webapp/WEB-INF/flows/registration/registration.xml
```

works. However, when run from `workspace`, that path is missing the `application-web/` prefix. Verify this in the build configuration rather than fixing it with a drive path specific to the author's machine.

### Resources from the Test Classpath

If the XML resides under `src/test/resources/flows/registration.xml`, build tools typically place it on the test runtime classpath at `flows/registration.xml`. When declaring it as a classpath resource, use the **packaged path**, without the `src/test/resources` prefix.

**Incorrect** example when using the classpath factory:

```java
return factory.createClassPathResource(
    "src/test/resources/flows/registration.xml", getClass()
);
```

Reasonable example when the resource is at the classpath root:

```java
return factory.createClassPathResource(
    "/flows/registration.xml", getClass()
);
```

However, if the test must check production XML under `src/main/webapp`, make sure it is actually present on the corresponding classpath before choosing the classpath approach.

### Should XML Be Placed Inside a JAR?

Yes, if the application/runner genuinely consumes classpath resources. `ClassPathResource` can read resources on the classpath even inside an appropriate artifact; however, a **filesystem path into a JAR** is not a normal file path. Choose the factory based on how the resource is packaged and accessed.

## 11. Verifying the Test Actually Exercises the Right XML

A test that only asserts "no exception on startup" can miss loading the wrong flow. For stronger protection:

1. **Name the test after the flow:** `RegistrationFlowXmlTests`, rather than a generic `FlowTest`.
2. **Declare a single primary resource:** in `getResource(...)`.
3. **Verify distinctive states:** `contact` and the `next` transition to `review`.
4. **Verify the data contract:** the `draft` variable exists in the right scope, if declared by the flow.
5. **Verify key actions/subflows:** when an event fires, the flow calls the right dependency.
6. **Stay consistent with production:** avoid stale test XML copies.
7. **Add a regression check for past path/ID issues:** if the XML moves, the test should fail clearly.

Example:

```java
public void testDefinitionAndMainTransition() {
    startFlow();

    assertCurrentStateEquals("contact");
    assertNotNull(getFlowScope().get("draft"));

    signalEvent("next");
    assertCurrentStateEquals("review");
}
```

This test **does not prove** that HTML forms send `_eventId_next`, fields bind properly, or HTTP sessions persist. It proves the test harness built a definition sufficient to start and handle the main transition. To verify URLs and real forms, add HTTP integration tests through Spring MVC.

### Distinguishing XML Loading from Behavioral Testing

| Check | What it proves |
|---|---|
| Resource path exists | The test runner located the file or classpath resource |
| Flow builder builds definition | The XML fits the flow-building mechanism in the test context |
| `startFlow()` reaches `contact` | The flow initializes under test conditions |
| `signalEvent("next")` reaches `review` | The tested transition/event works |
| `GET /registration` via MVC | URL and flow registry are integrated properly |
| `POST` with session/execution key | The web path can resume the flow |

Do not use a file-existence check to conclude "the flow operates correctly."

## 12. Troubleshooting Common XML Resource Errors

### 12.1. Resource Not Found

**Symptom:** the test fails while building the flow; logs state the file or classpath resource does not exist.

**Check:**

- Does the path point to the **right file**?
- Is the file on the filesystem or packaged onto the classpath?
- What is the runner's working directory?
- Is the file packaged into `testRuntimeClasspath` or the equivalent artifact?
- Is there a casing mismatch when CI runs on a case-sensitive filesystem?

**Resolution:** use the proper factory, path, and build configuration; do not randomly duplicate XML files.

### 12.2. XML Parse/Build Error

**Symptom:** the XML is read, but the flow builder reports errors on namespace, schema, attributes, or expressions.

**Check:** XML content, the `http://www.springframework.org/schema/webflow` namespace, schema location, SWF version, state/transition syntax, and dependent beans. This is a **definition or builder-context** error, not necessarily a resource path issue.

### 12.3. Bean Not Found at Flow Runtime

**Symptom:** the test reaches `<evaluate expression="registrationService...">` and fails because the bean does not exist.

**Resolution:** override `configureFlowBuilderContext(...)` and call `registerBean(...)` with the exact name. If the real flow uses a factory/service with deep dependencies, prefer stubbing at the right layer rather than booting the entire production stack inside a flow test.

### 12.4. Parent Flow Model Not Found

**Symptom:** the child flow inherits states/configs from a parent flow, but the build cannot resolve the parent.

**Resolution:** confirm inheritance rules and override `getModelResources(...)` with the **actual parent model resources**. Do not use this fix for unrelated subflow lookup failures.

### 12.5. Subflow ID Not Registered

**Symptom:** the main flow runs but fails when transitioning to a `subflow-state`.

**Resolution:** verify the `subflow` attribute and ensure the test registry contains the matching flow ID; create a stub subflow via the builder context or load the subflow definition appropriately.

### 12.6. Test Passes Against an Old XML Copy

**Symptom:** production `registration.xml` is modified, yet flow tests still PASS under the old states/transitions.

**Resolution:** check which copy `getResource(...)` points to. Prefer loading a **single source of truth** when verifying production definitions; if a separate test fixture is intentional, document its fixture nature clearly.

### 12.7. Test Uses Incompatible APIs or Runners

**Symptom:** compilation fails on `getResource`, missing `MockFlowBuilderContext`, tests are not discovered by the runner, or Java/Jakarta/Servlet incompatibilities occur.

**Resolution:** identify the active SWF version, consult the matching Javadoc, and run tests with an engine compatible with the test base class (JUnit 3-style). Do not assume JUnit 5 `@Test` examples automatically work with the legacy test base class.

## 13. Practice Exercise: Testing Two XML Flows

Suppose a project has two flows:

```text
src/main/webapp/WEB-INF/flows/
├── booking/booking.xml
└── booking-confirmation/booking-confirmation.xml
```

**Part A — Testing the Primary XML**

1. Create `BookingFlowXmlTests` extending `AbstractXmlFlowExecutionTests`.
2. Override `getResource(FlowDefinitionResourceFactory)` and select `booking/booking.xml` via `createFileResource(...)`.
3. Start the flow and assert the initial state and flow-scope variables.
4. Dispatch a valid event and assert the transition to the next state.
5. Temporarily change the resource path to a nonexistent path and observe how the test fails; then restore the right path.

**Part B — Trying the Classpath**

1. Create a separate XML fixture in `src/test/resources/com/example/booking/booking-fixture.xml`.
2. Use `createClassPathResource("booking-fixture.xml", getClass())` from a test class in the same package.
3. Explain why this test only proves the fixture is valid if the production XML is a different file.
4. Compare the impact of working directory on Part A and Part B.

**Part C — Testing Dependencies**

1. Add an action in XML calling `bookingService.prepare()` when the flow starts.
2. Override `configureFlowBuilderContext(...)` and register `StubBookingService` under the exact name `bookingService`.
3. Assert the action calls the stub as expected.
4. If the flow inherits `common.xml`, add `getModelResources(...)` to return the parent resource.
5. If the flow invokes subflow `booking-confirmation`, register the subflow separately in the test context; **do not** substitute subflow registration by adding this XML to the parent model resources array.

### Self-Check Questions

**1. What is the primary method to override to specify the XML in `AbstractXmlFlowExecutionTests`?** `getResource(FlowDefinitionResourceFactory)`, returning a `FlowDefinitionResource`.

**2. When should `createClassPathResource` be used?** When the XML is accessible on the test classpath with a well-defined path/class anchor.

**3. Why can `createFileResource("src/...")` pass in an IDE yet fail on CI?** Relative paths depend on the runner's working directory or project/artifact layout.

**4. Is `getModelResources(...)` used to load every subflow?** No. It supplies related flow models, typically **parent flows in inheritance**; subflows must be registered in the appropriate test context/registry.

**5. Does a successfully loaded XML flow prove `GET /booking` works through Spring MVC?** No. URLs, handler mappings, executors, views, and sessions must be tested separately over HTTP.

**6. Why assert a distinctive state after `startFlow()`?** To reduce the risk of loading the wrong resource and falsely concluding success just because a file exists.

## 14. Checklist When Declaring Resources for Flow Tests

- [ ] Identified the **exact XML flow** the test is meant to verify.
- [ ] `getResource(...)` returns a valid `FlowDefinitionResource`.
- [ ] Chose `createFileResource` or `createClassPathResource` appropriately for where the resource lives.
- [ ] For file paths, checked both IDE and CI working directories.
- [ ] For classpath resources, checked the post-build/packaged path and package anchor.
- [ ] Not accidentally testing an old XML copy instead of the production definition.
- [ ] If the flow uses inheritance, declared parent model resources properly via `getModelResources(...)`.
- [ ] If the flow invokes external beans, registered stubs/mocks with exact names in the builder context.
- [ ] If the flow calls subflows, populated the test registry/builder context with the needed subflows.
- [ ] The test actually calls `startFlow()`, verifies the state, and exercises at least one key transition.
- [ ] The test runner is compatible with the SWF API and JUnit style used by the test base class.
- [ ] URL/form/session behavior is verified with separate HTTP tests when within application scope.

**Conclusion:** In Spring Web Flow, `getResource(FlowDefinitionResourceFactory)` determines **which XML definition is fed into the test engine**. Choosing the right filesystem or classpath resource is foundational; `getModelResources` handles inherited resources, while `configureFlowBuilderContext` supplies dependencies so the flow can run in tests. When these mechanisms are properly distinguished, you can trust that `startFlow()` and `signalEvent(...)` are testing *the right journey*, rather than another resource that happens to exist in the project.

### References

- [Spring Web Flow Reference Guide — Testing flows (2.5.x)](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/testing.html)
- [Spring Web Flow API — AbstractXmlFlowExecutionTests](https://docs.spring.io/spring-webflow/docs/2.5.x/api/org/springframework/webflow/test/execution/AbstractXmlFlowExecutionTests.html)
- [Spring Web Flow API — FlowDefinitionResourceFactory](https://docs.spring.io/spring-webflow/docs/2.4.5.RELEASE/api/org/springframework/webflow/config/FlowDefinitionResourceFactory.html)
