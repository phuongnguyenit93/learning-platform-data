# Roles of spring-webflow, spring-binding, and spring-faces

When starting with **Spring Web Flow** (`SPRING_WEB_FLOW`), learners quickly notice several similarly named artifacts in `pom.xml` or `build.gradle`: `spring-webflow`, `spring-binding`, and `spring-faces`. They belong to the same Spring Web Flow ecosystem yet handle **different responsibilities**. Understanding each module's boundaries helps you choose just enough dependencies, diagnose binding/navigation errors, and avoid mixing incompatible libraries during upgrades.

The **Platform and Versions** chapter places these three modules in the overall picture of a multi-step web application: **state → event → transition**, form binding and validation, storing data in scopes, navigating with Spring MVC or JavaServer Faces (JSF), and resuming the flow after each HTTP request. This lesson uses an account registration flow as a running example. Artifact names and explanations here reflect the familiar structure of the Spring Web Flow 2.x line; for other lines or releases, verify the documentation and actual artifacts before applying.

## 1. Why Does Spring Web Flow Have Multiple Modules?

An account registration app may need to:

1. Display the account information form.
2. Receive input, convert types, and validate fields.
3. When the user clicks **Continue**, move to the review step.
4. When clicking **Back**, retain previously entered data.
5. When clicking **Confirm**, call the account creation service and end the flow.

To support all five operations, the framework needs three groups of capabilities:

- **Flow orchestration:** define states, events, transitions, scopes, and the lifecycle of a flow execution.
- **Binding and validation:** receive form values, assign them to a model, convert types, and report errors to the user.
- **UI technology integration:** turn HTTP requests and events from Spring MVC or JSF into flow interactions, then render the right screen.

The three corresponding artifacts can be visualized as follows:

```mermaid
flowchart TD
    A["Browser / HTTP request"] --> B{"UI technology"}
    B --> C["Spring MVC: FlowHandlerMapping / FlowHandlerAdapter"]
    B --> D["JSF: spring-faces integration"]
    C --> E["spring-webflow: FlowExecutor, state, event, transition"]
    D --> E
    E <--> F["spring-binding: binder, conversion, validation, messages"]
    E <--> G["FlowExecutionRepository: restore execution"]
    E --> H["Business service / persistence / database"]
```

The diagram emphasizes **responsibilities**, not an exact Maven dependency graph for every version. For instance, `spring-binding` usually appears as a dependency of `spring-webflow`, while `spring-faces` is only needed when integrating a JSF version supported by the target line.

## 2. Quick Comparison Table of the Three Artifacts

| Artifact | Primary responsibility | Notable components or concerns | When usually needed? |
| --- | --- | --- | --- |
| `org.springframework.webflow:spring-webflow` | **Flow engine**: definition, execution, navigation, and state management | `FlowDefinitionRegistry`, `FlowExecutor`, `view-state`, `action-state`, `transition`, scopes | Whenever an app uses Spring Web Flow to manage multi-step journeys |
| `org.springframework.webflow:spring-binding` | **Binding infrastructure** used by Web Flow: type conversion, property assignment, validation, and error messaging | Bean property binding, conversion, message/validation infrastructure in `org.springframework.binding.*` | Usually pulled in as a dependency of `spring-webflow`; only declare directly if the app uses its API or build policy requires it |
| `org.springframework.webflow:spring-faces` | **Integrates Web Flow with JSF/Jakarta Faces**, connecting the UI component lifecycle to flows | JSF view handling, events, and navigation per that version's Faces/Web Flow integration | When the app actually uses JSF and a compatible `spring-faces` version is confirmed |

The group/artifact names in the table are standard conventions. Do not assume you can pick **any** version for them: check release notes, repositories, and your project's dependency tree.

A common misconception: `spring-faces` is not "a flow engine replacing `spring-webflow`"; it is a UI integration layer. Likewise, `spring-binding` is not a navigation framework; it serves data operations used by the flow engine.

## 3. spring-webflow: State and Transition Orchestration Engine

`spring-webflow` is the core. It models a web journey as **a flow definition**: a collection of states, events, and transitions. The framework manages starting flows, resuming flows by execution key, running actions, keeping data in scopes, and ending flows.

Core concepts:

| Concept | Meaning | Account registration example |
| --- | --- | --- |
| `FlowDefinitionRegistry` | Stores and looks up flow **definitions** by ID | Flow with ID `registration` |
| `FlowExecutor` | Orchestrates **one execution** of a flow, runs states, and handles events | An ongoing account registration |
| `FlowExecutionRepository` | Saves/restores an execution or snapshot per configuration | User submits the form on step 2 |
| `view-state` | State waiting for user interaction with a view | `enterAccount`, `reviewAccount` |
| `action-state` | State executing an action/service and handling its outcome | `createAccount` |
| `transition` | Rule moving from current state to another when an event occurs | `on="continue" to="reviewAccount"` |
| `end-state` | Terminates the flow | `completed`, `cancelled` |
| `flowScope` | Data existing for the lifetime of a flow execution | Variable `registration` holding the form |

A sample XML flow:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow-2.0.xsd"
      start-state="enterAccount">

    <var name="registration"
         class="com.example.registration.RegistrationForm" />

    <view-state id="enterAccount"
                view="registration/account"
                model="registration">
        <transition on="continue" to="reviewAccount" />
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>

    <view-state id="reviewAccount"
                view="registration/review">
        <transition on="back" to="enterAccount" />
        <transition on="confirm" to="createAccount" />
    </view-state>

    <action-state id="createAccount">
        <evaluate expression="registrationService.create(registration)" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

The main point of the example is that **Web Flow decides how the journey moves through screens and actions**. This is not a standalone runnable app: you also need `RegistrationForm`, the service, registry/executor configuration, MVC/JSF integration, and matching views.

Specifically, `registrationService.create(...)` must handle transactions, authentication, permission checks, and idempotency per business rules. `spring-webflow` orchestrates when to call the service; it does not automatically become a database persistence layer or user management service.

## 4. spring-binding: Receiving Forms and Ensuring Data Enters the Right Model

Users do not send Java objects directly when submitting an HTML form. The HTTP request carries parameters such as:

```text
email=an@example.test
age=21
_eventId_continue=1
```

The application must bind `email` and `age` into a `RegistrationForm` instance. If `age` is declared as `Integer`, a conversion mechanism must turn `"21"` into an integer; if `age=abc`, an error must be recorded rather than silently treating the data as valid.

`spring-binding` provides the foundation for **binding, conversion, validation, and message context** operations used by Web Flow. Most flow authors interact with these capabilities through `view-state`, `model`, `binder`, and error-reporting mechanisms rather than coding internal classes directly.

Sample JavaBean:

```java
package com.example.registration;

public class RegistrationForm {
    private String email;
    private Integer age;

    public RegistrationForm() {
    }

    public String getEmail() {
        return email;
    }

    public void setEmail(String email) {
        this.email = email;
    }

    public Integer getAge() {
        return age;
    }

    public void setAge(Integer age) {
        this.age = age;
    }
}
```

Explicit binder declaration inside a `view-state`:

```xml
<view-state id="enterAccount"
            view="registration/account"
            model="registration">
    <binder>
        <binding property="email" required="true" />
        <binding property="age" required="true" />
    </binder>

    <transition on="continue" to="reviewAccount" />
    <transition on="cancel" to="cancelled" bind="false" />
</view-state>
```

This snippet does three things:

1. `model="registration"` selects the **target object** for the binder to update.
2. `<binding property="...">` declares **the properties allowed** from the form.
3. `required="true"` marks required input fields enforced by the binder.

If business rules require `age >= 18` or a valid email format, corresponding **validation** is still needed. Successful binding only proves the data could be converted and assigned; it does not prove the value is valid for business rules.

### Distinguishing Binding, Conversion, and Validation

| Step | Question | Example case |
| --- | --- | --- |
| Binding | Can field `age` map onto the target property? | `age` must have a setter or valid binding path |
| Conversion | Can `"21"` become an `Integer`? | `"abc"` causes a conversion error |
| Validation | Does the user qualify to register? | `age=12` converts cleanly yet may be invalid |
| Message | How is error info returned to the view? | Error text next to the `age` input |

The actual sequence depends on how the binder, validator, and transitions are configured. A conversion/validation error can keep the view re-rendered; sending the `continue` event must not be assumed to mean the flow succeeded in transitioning.

## 5. How Does spring-binding Differ from Spring MVC WebDataBinder?

Applications using Spring MVC are often familiar with `@ModelAttribute`, `WebDataBinder`, and Spring MVC converters/validators. Note this distinction:

- **Spring MVC** binds objects inside controllers or MVC-managed handlers.
- **Spring Web Flow** binds models **per view-state and flow execution**, using Web Flow/Spring Binding infrastructure.
- Both mechanisms share concepts like bean properties, converters, validators, or messages, yet you should **not assume** every MVC customization automatically applies to all Web Flow expressions and binders.

For example, adding a formatter or converter to Spring MVC configuration does not guarantee you configured the conversion service used by the **flow builder**. When dates, enums, or currencies fail to convert inside a flow, inspect the conversion service of the right layer.

Spring Binding does not replace Spring MVC request mapping. Requests must still route to the flow via MVC configuration; binding only starts when a matching model and view-state exist.

## 6. spring-faces: Dedicated Integration for JSF Applications

**JavaServer Faces (JSF)** is a component-based UI technology with a request/render lifecycle, input components, converters, validators, and navigation. In modern Jakarta EE, JSF is commonly called **Jakarta Faces**.

For apps using JSF to render flow screens, `spring-faces` is the module that **integrates Spring Web Flow with JSF**. It helps the two systems coordinate view rendering, events, and navigation within what **that specific Spring Web Flow/JSF line** supports.

```mermaid
flowchart LR
    A["JSF Facelets / UI components"] --> B["JSF lifecycle: input, conversion, validation, action"]
    B --> C["spring-faces integration"]
    C --> D["spring-webflow: state / event / transition"]
    D --> E["Flow scopes and execution"]
```

Key considerations when using `spring-faces`:

- JSF has its **own component lifecycle**, so form postbacks, converters, validators, and error messages must be tested under the JSF mechanism.
- Web Flow still governs the **overall journey**: which state is displayed, which event triggers which transition, and which data stays in scopes.
- Flow scopes and variables must integrate properly so JSF views can reference the managed model.
- Events from JSF actions must wire into Web Flow's navigation mechanism per adapter configuration.
- Do not assume an arbitrary JSF component, including third-party libraries, is compatible just because `spring-faces` is on the classpath.

Facelets snippet illustrating the UI side:

```xml
<h:form xmlns:h="http://xmlns.jcp.org/jsf/html">
    <h:outputLabel for="email" value="Email" />
    <h:inputText id="email" value="#{registration.email}" />
    <h:message for="email" />

    <h:commandButton value="Continue" action="continue" />
</h:form>
```

This is only an example of **JSF components and an action outcome**, not a complete standalone Web Flow view. Facelets namespaces and event mapping rules must be verified for the **exact JSF/Jakarta Faces and Web Flow version**: do not copy URIs from an older-generation JSF app into a newer Jakarta runtime. In newer Jakarta Faces versions, component namespaces can also change according to that line's documentation.

### When Is spring-faces Not Needed?

If the project uses **Spring MVC + JSP**, **Thymeleaf**, or a non-JSF view technology, `spring-webflow` still handles flow orchestration. In that case, `spring-faces` is generally **unnecessary**; adding it only increases dependency count and out-of-scope JSF compatibility risk.

In particular, **Spring form tags** in JSP belong to Spring MVC's own form tag library, not proof that the application uses `spring-faces`.

## 7. Choosing Dependencies by UI Technology

A Spring MVC project using Web Flow normally starts from the central artifact:

```xml
<!-- Maven: Web Flow for a Spring MVC application -->
<properties>
    <spring-webflow.version>TARGET_VERIFIED_VERSION</spring-webflow.version>
</properties>

<dependencies>
    <dependency>
        <groupId>org.springframework.webflow</groupId>
        <artifactId>spring-webflow</artifactId>
        <version>${spring-webflow.version}</version>
    </dependency>
</dependencies>
```

In many Web Flow releases, `spring-webflow` **already pulls in `spring-binding` transitively**. Therefore, you do not need to declare `spring-binding` directly just for form binding to work, provided the actual dependency tree includes it and no exclusion removes it.

If the application **uses APIs directly** from `org.springframework.binding.*`, or build policy requires declaring directly used dependencies, you may declare `spring-binding` at the matching compatible version:

```xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-binding</artifactId>
    <version>${spring-webflow.version}</version>
</dependency>
```

If the application uses **JSF with a confirmed supported `spring-faces` version**, add the Faces integration:

```xml
<dependency>
    <groupId>org.springframework.webflow</groupId>
    <artifactId>spring-faces</artifactId>
    <version>${spring-webflow.version}</version>
</dependency>
```

`TARGET_VERIFIED_VERSION` is a **placeholder**, not a buildable version. Sharing the same version property only expresses the intent to **align module versions** within one release line; verify which artifacts are actually published, required dependencies, and the support matrix before use.

Corresponding Gradle Groovy DSL example:

```groovy
def webFlowVersion = providers.gradleProperty("springWebflowVersion").get()

dependencies {
    implementation "org.springframework.webflow:spring-webflow:$webFlowVersion"

    // Only when using spring-binding APIs directly:
    // implementation "org.springframework.webflow:spring-binding:$webFlowVersion"

    // Only when using JSF and target integration is verified:
    // implementation "org.springframework.webflow:spring-faces:$webFlowVersion"
}
```

```properties
# gradle.properties - replace with a verified version
springWebflowVersion=TARGET_VERIFIED_VERSION
```

A Spring MVC app also needs Spring MVC components, a view resolver, and corresponding HTTP configuration. The `spring-webflow` artifact does not auto-generate controllers, security, persistence, or full view configuration for every application type.

## 8. The Dependency Tree Reveals Real Runtime Relationships

A direct declaration is only **build intent**, not a guarantee that the runtime resolves that exact version. Dependency management, BOMs, exclusions, or conflict resolution can make the final version differ from expectations.

With Maven:

```bash
mvn dependency:tree -Dincludes=org.springframework.webflow
```

With Gradle:

```bash
./gradlew dependencies --configuration runtimeClasspath
./gradlew dependencyInsight --dependency spring-binding --configuration runtimeClasspath
```

On Windows, use the `gradlew.bat` wrapper as appropriate. These commands are examples for learners to run in an **application project** with the corresponding build tool.

Data to record after running:

| To verify | Expected outcome |
| --- | --- |
| `spring-webflow` | Matches the approved version, not forced to another release |
| `spring-binding` | Present when needed and at a version compatible with Web Flow |
| `spring-faces` | Present only when JSF integration requires it and supports target line |
| Spring Framework | Web/MVC/Context/TX modules compatible with Web Flow |
| JSF/Jakarta Faces | Supported API and implementation if using Faces |
| Servlet/Jakarta Servlet | API matching the active container and Spring line |
| Validation/conversion | Providers and converters fitting the UI/binding technology |
| Duplicate/conflicting libs | No mixed binary APIs or namespaces causing failures |

**Having multiple Web Flow artifacts is not automatically wrong.** All three artifacts coexisting can be right in a JSF application. What matters is whether they form **a supported combination** and serve the application's actual UI technology.

## 9. Versions and the javax/Jakarta Boundary

The names of the three artifacts may look familiar, yet the **Java EE/Jakarta EE APIs** each version interacts with are not necessarily identical. When upgrading platforms, inspect the entire chain:

```text
JDK
  ↓
Spring Framework / Spring Boot (if any)
  ↓
Spring Web Flow + Spring Binding
  ↓
Spring MVC or Spring Faces / JSF
  ↓
Servlet container, validation, security, persistence
```

Common examples:

- Legacy Servlet lines use `javax.servlet.*`; newer Jakarta Servlet platforms use `jakarta.servlet.*`. These two class families cannot be interchanged by adding both API JARs simultaneously.
- With JSF, `javax.faces.*` and `jakarta.faces.*` belong to different API families. The `spring-faces` release and JSF implementation must match **in Java signatures as well as view lifecycle**.
- Validation constraints also span `javax.validation.*` and `jakarta.validation.*` generations; align both API and implementation.
- If the app uses the Spring Boot BOM, do not assume it manages every Spring Web Flow artifact. Verify dependency management for the target Boot version.

Do not invent a rule like "Web Flow X always runs with Framework Y" without consulting **release notes/reference documentation for the target version**. In particular, a target Spring Framework supporting Jakarta does not automatically prove an older-line `spring-faces` artifact supports Jakarta Faces.

### Documentation to Open When Locking Versions

- [Spring Web Flow project](https://spring.io/projects/spring-webflow): project details and documentation links.
- [Spring Web Flow releases](https://github.com/spring-projects/spring-webflow/releases): releases, release notes, and related docs.
- [Spring Web Flow repository](https://github.com/spring-projects/spring-webflow): source code and build metadata by tag.
- [Spring Framework reference](https://docs.spring.io/spring-framework/reference/): platform requirements and MVC configuration.

These links are **starting points for lookup**. When making an upgrade decision, pick the exact tag/version and read release notes for **intermediate versions** between current and target, plus JSF/Servlet docs if used.

## 10. How Does a Request Flow Through the Three Modules?

Suppose the application uses JSF. The user opens the `registration` flow, enters `email`, and clicks **Continue**:

```mermaid
sequenceDiagram
    participant U as User
    participant F as JSF view / spring-faces
    participant W as spring-webflow
    participant B as spring-binding
    participant S as Business service

    U->>F: Enter email + click Continue
    F->>W: UI event
    W->>B: Process binding/model per configured integration
    B-->>W: Result or data errors
    W->>W: Evaluate transition of current state
    W-->>F: Render next view or errors
    U->>F: Confirm on review step
    F->>W: Confirm event
    W->>S: Invoke action to complete business logic
    S-->>W: Outcome
    W-->>F: End flow / navigate to result
```

This diagram shows **conceptual collaboration**. In a real JSF deployment, some component conversion/validation happens inside the JSF lifecycle; not every field follows the exact same binder call path as JSP. Documentation and testing of the active integration version determine the exact callback order.

With **Spring MVC + JSP/Thymeleaf**, `spring-faces` does not participate: the MVC adapter forwards the request to `FlowExecutor`, Web Flow uses its binding infrastructure to process the model per view-state config, and the view returns through the view resolver.

## 11. Two Application Configurations to Choose From

### Case A: Registration via Spring MVC + JSP or Thymeleaf

The architecture may include:

- `spring-webflow` orchestrating the `registration` flow.
- `spring-binding` brought onto the classpath via Web Flow's dependency to power view-state form binding/validation.
- Spring MVC `FlowHandlerMapping` and `FlowHandlerAdapter` routing requests.
- JSP/Thymeleaf views rendering forms and sending events, typically using continuation URLs generated by Web Flow.

Illustrative Spring XML configuration once the `webflow` namespace is declared:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        id="registration"
        path="/WEB-INF/flows/registration/registration-flow.xml" />
</webflow:flow-registry>

<webflow:flow-executor
    id="flowExecutor"
    flow-registry="flowRegistry" />

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerMapping">
    <property name="flowRegistry" ref="flowRegistry" />
</bean>

<bean class="org.springframework.webflow.mvc.servlet.FlowHandlerAdapter">
    <property name="flowExecutor" ref="flowExecutor" />
</bean>
```

This configuration snippet omits namespace declarations, `DispatcherServlet`, view resolvers, and business beans. It illustrates the **registry → executor → MVC mapping/adapter** relationship; `spring-faces` is not needed simply because the app has forms.

### Case B: Registration with JSF/Facelets

The app can still use `spring-webflow` to manage flows, `spring-binding` for general framework binding capabilities, and `spring-faces` to bridge UI components and the JSF lifecycle. Alongside the three artifacts, you need a compatible **JSF API + implementation + view technology** and integration configuration for the target Web Flow version.

Do not copy Case A's MVC `FlowHandlerAdapter` setup wholesale as your complete JSF configuration. JSF postback handling, EL, `FacesServlet`, view handlers, and specific integrations must be configured per the chosen version's documentation.

If the JSF app uses rich components, converters, or stateful widgets, dedicated testing for **view restoration**, postbacks, and validation is mandatory to verify the integration works properly.

## 12. Error Symptoms and Which Module to Inspect First

| Symptom | First component to inspect | Evidence to collect |
| --- | --- | --- |
| Flow ID not found | `spring-webflow` registry/MVC mapping | Flow ID, XML resource, `FlowDefinitionRegistry` |
| `BeanCreationException` building executor | `spring-webflow` and Spring config | `Caused by`, missing beans, version conflicts |
| Right event sent without changing state | Flow states/transitions and validation | State ID, event ID, error messages on view |
| Input `age=abc` fails conversion | Web Flow binding/conversion or JSF converter | Field, target Java type, converter, detailed error |
| Form messages not displayed | Message/validation/view integration | Message context, JSP/JSF renderer/tags, and lifecycle |
| JSF postback or action fails to resume flow | `spring-faces`, JSF, and Web Flow integration | JSF version, view ID, event, Faces lifecycle, logs |
| `ClassNotFoundException` involving Faces | JSF/Faces API or `spring-faces` version | Class name, dependency tree, `javax` vs. `jakarta` |
| `NoSuchMethodError` in Web Flow/Binding | Binary dependency conflict | Resolved versions of `spring-webflow`/`spring-binding` |
| Refresh/Back loses state | `FlowExecutionRepository`, session, and flow config | Execution key, timeout, snapshot policy |
| Security error on submit | Spring Security/CSRF and flow integration | HTTP status, filter chain, tokens, and permissions |

This table is a **starting guide**, not an automatic verdict. A form error can stem from a view sending the wrong field, a missing setter on the model, validation blocking a transition, or a lost session; trace from the actual HTTP request to the flow state before blaming an artifact.

You can enable logging in a Spring Boot application to gather context:

```properties
logging.level.org.springframework.webflow=DEBUG
logging.level.org.springframework.binding=DEBUG
```

If using JSF, also enable loggers for your chosen JSF implementation. Actual logger packages and verbosity vary by version; avoid logging sensitive form data or full execution keys into public logs.

## 13. Minimum Tests to Prove the Modules Cooperate Properly

Do not treat "the project compiles" as the sole criterion. Verify in layers:

| Test group | Objective | How to verify |
| --- | --- | --- |
| Dependency | Modules and resolved versions are valid | Print dependency tree; check duplicate artifacts, wrong versions, javax/Jakarta |
| Registry | `spring-webflow` builds flows | `ApplicationContext` starts, flow ID is present |
| State/event | Navigation works | Submit `continue`, `back`, `cancel`, `confirm` events |
| Binding | Model receives right properties | Form sends `email`, `age=21`; object holds expected values |
| Conversion | Input types are accurate | `age=abc` is rejected with an appropriate error |
| Validation | Business rules block invalid data | `age` below threshold cannot advance to confirmation |
| Scope | Data persists across states | Returning to previous screen does not lose form data unexpectedly |
| HTTP/session | Execution resumes properly | Refresh, Back/Forward, timeout, multiple tabs |
| JSF (if used) | `spring-faces` integrates JSF properly | Postback, converters, validators, actions, view restoration |
| Security | Flow is protected | Verify CSRF, authentication, authorization on sensitive actions |

Example registration test sequence:

1. Open `/registration` (per project URL mapping) and confirm initial state is `enterAccount`.
2. Submit form with valid `email` and `age=abc`. View stays on current step and displays a conversion error.
3. Fix to `age=21` and send event `continue`; confirm state transitions to `reviewAccount`.
4. Click `back`; confirm the model still holds previously entered data.
5. Click `confirm`; confirm the business service executes with validated data and the flow ends cleanly.
6. If using JSF, run the sequence through JSF postbacks rather than only calling the executor directly in unit tests.

If binding tests fail, pinpoint the error in **input names, getters/setters, converters, validators, or lifecycle**, rather than hastily adding `spring-binding` again when it is already on the classpath.

## 14. Common Misconceptions

**"To use Web Flow you must declare all three artifacts."** False for typical Spring MVC/JSP apps: `spring-webflow` is the core module, `spring-binding` is usually present transitively, and `spring-faces` only serves compatible JSF applications.

**"spring-binding automatically validates all business rules."** Binding and conversion do not replace business rules. A field can convert cleanly yet still be invalid, and validators must be properly registered/configured.

**"spring-faces is the UI technology used automatically whenever flow XML exists."** No. Flow XML defines navigation; views are rendered by the configured UI technology and adapter. Adding an artifact does not turn JSP into JSF.

**"Modules sharing a groupId are always compatible with every Spring Framework version."** No. Cross-check Java, Spring, Servlet, Validation, and JSF baselines for the exact target release. In particular, the `javax.*`/`jakarta.*` boundary can cause binary errors even when dependencies resolve.

**"Updating just the spring-webflow version is enough."** Transitive dependencies and integration adapters can be affected. Record the dependency tree before and after, then run regression tests on key flows.

## 15. Practice Exercise: Choosing the Right Dependencies for Three Apps

Three applications all want a registration flow:

- **App A:** Spring MVC + Thymeleaf, multi-step flow, no JSF.
- **App B:** Spring MVC + JSP, wants to call an API in `org.springframework.binding.*` directly from application code.
- **App C:** JSF/Facelets + Spring Web Flow, has custom JSF validators and needs postbacks in view-states.

**Questions:**

1. Which artifact is **required for orchestration** in all three applications?
2. When should `spring-binding` be declared directly?
3. Which application needs to consider `spring-faces`?
4. Why can't you lock the versions of the three artifacts solely because they share the same `groupId`?
5. Name at least three tests specific to App C.

**Suggested answers:**

| App | Initial dependency choice | What must be verified |
| --- | --- | --- |
| A | `spring-webflow`; `spring-binding` provided by dependency tree when needed | Spring MVC mapping/adapter, binder, Thymeleaf views, and flow states |
| B | `spring-webflow`; may declare `spring-binding` directly since code uses its API | Align versions, avoid duplicate declarations causing overrides |
| C | `spring-webflow` + matching-line `spring-faces`; `spring-binding` via dependency tree | JSF/Servlet/Jakarta compatibility, postback, custom converters/validators, and view restoration |

Versions must be verified from specific releases and the compatibility matrix of Spring Framework, JDK, Servlet, and JSF. For App C, test at minimum: **JSF actions trigger the right flow events**, **JSF validators/converters handle invalid input properly**, and **back/reloading views preserves state as designed**. Add tests for session timeout, multiple tabs, and access control for workflows handling important data.

**Key takeaway:** `spring-webflow` is the **orchestration engine**, `spring-binding` is the **data binding and checking infrastructure**, and `spring-faces` is the **JSF integration layer when JSF is used**. Understanding the responsibilities and compatible versions of each module lets you implement multi-step journeys through states, events, and transitions with Spring MVC or Faces without entangling navigation logic, binding, and view technologies.
