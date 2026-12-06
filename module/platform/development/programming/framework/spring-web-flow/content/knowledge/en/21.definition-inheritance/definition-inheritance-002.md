# Registering a Parent Flow and Marking Definitions Abstract

## 1. Why Do We Need a Parent Flow in Spring Web Flow?

In **Spring Web Flow**, multi-step web journeys are described using `state`, `event`, `transition`, and `subflow` elements. An order checkout process might include entering an address, reviewing the order, and confirming; an account registration process might include entering details, reviewing, and completing. Although their business logic differs, both can share a **Cancel** event, several common states, or similar error-handling policies.

**Flow inheritance** lets you declare shared parts in a **parent flow**, then merge that configuration into **child flows** while building the definition. When a parent flow serves solely as a template, the `abstract="true"` attribute makes it explicit that it **must not be launched directly**.

This lesson belongs to the **Definition Inheritance** chapter of the `SPRING_WEB_FLOW` module. The goal is to register a parent flow with the right ID, mark it abstract, have child flows inherit from it, and then verify execution and configuration errors. These concepts relate directly to multi-step journeys, state/session management, validation, Spring MVC, testing, and flow recovery.

After this lesson, you will be able to:

1. Distinguish between **flow definition inheritance**, **registry hierarchies**, **state inheritance**, and **subflow invocation**.
2. Register a parent flow in `FlowDefinitionRegistry` using XML and Java configuration.
3. Use `<flow abstract="true">` for templates and `<flow parent="...">` for child flows.
4. Reuse global transitions and end-states across multiple flows.
5. Understand the limits of the merge algorithm, duplicate IDs, and multiple parent flows.
6. Verify lookup/launch behavior, diagnose errors, and choose an appropriate scope of application.

## 2. Which Objects Participate in Inheritance?

```mermaid
flowchart TD
    R["FlowDefinitionRegistry"]
    P["shared-common-flow.xml\nID: shared-common\nabstract=true"]
    C1["checkout-flow.xml\nparent=shared-common"]
    C2["registration-flow.xml\nparent=shared-common"]
    X["FlowExecutor"]
    E1["User A's checkout FlowExecution"]
    E2["User B's registration FlowExecution"]
    R --> P
    R --> C1
    R --> C2
    P -. "Merge configuration" .-> C1
    P -. "Merge configuration" .-> C2
    X --> C1
    X --> C2
    C1 --> E1
    C2 --> E2
```

The registry enables the system to **look up flow definitions by ID**. Both the parent flow and child flows must have definitions that can be resolved in the appropriate registry. The child flow declares the parent ID via `parent`; the builder merges parent and child elements before creating the executable definition.

**There is no separate flow execution for a parent template just because it is inherited.** Users still run `checkout` or `registration` with the state and data belonging to the corresponding execution.

| Component / Attribute | Responsibility | Example |
| --- | --- | --- |
| `FlowDefinitionRegistry` | Registers and looks up definitions by ID | `shared-common`, `checkout` |
| `<flow parent="...">` | Inherits configuration from one or more parent flows | `parent="shared-common"` |
| `<flow abstract="true">` | Marks a template that cannot be run directly | Root of `shared-common-flow.xml` |
| `FlowExecutor` | Launches/resumes runnable flows | Starting `checkout` |
| `FlowExecutionRepository` | Saves/restores a running execution | Continuing the checkout form across requests |
| `<subflow-state>` | Calls another flow at runtime | Choosing a shipping address |

You must distinguish definitions from user data: **flow inheritance is about building definitions**, not inheriting an HTTP session, `flowScope`, or a previous user's form object.

## 3. Registering a Parent Flow in FlowDefinitionRegistry

When a child flow declares `parent="shared-common"`, the value `shared-common` is a **definition ID**. It is neither a relative path to an XML file nor the name of a Spring bean. Therefore, merely creating a parent XML file is not enough: you must **register the parent in the flow registry**.

Suppose the application has this structure:

```text
src/main/webapp/WEB-INF/flows/
├── shared/
│   └── shared-common-flow.xml
├── checkout/
│   ├── checkout-flow.xml
│   └── views/
└── registration/
    └── registration-flow.xml
```

### 3.1. Explicit Registration with Spring XML

In a bean configuration file with the `webflow` namespace declared:

```xml
<webflow:flow-registry id="flowRegistry">
    <!-- Parent template: still must be registered so it can be looked up. -->
    <webflow:flow-location
        path="/WEB-INF/flows/shared/shared-common-flow.xml"
        id="shared-common" />

    <!-- Two flows that can actually be executed. -->
    <webflow:flow-location
        path="/WEB-INF/flows/checkout/checkout-flow.xml"
        id="checkout" />
    <webflow:flow-location
        path="/WEB-INF/flows/registration/registration-flow.xml"
        id="registration" />
</webflow:flow-registry>

<webflow:flow-executor
    id="flowExecutor"
    flow-registry="flowRegistry" />
```

The configuration above registers three IDs. **The `id` attribute is on `flow-location`** to assign a logical name; where *inheritance* and *abstract* are declared remains inside the flow XML files themselves. The example includes only the essential bean definitions; a real application needs `<beans>` and the corresponding namespaces/schemas.

Registering via `flow-location-pattern` or Java builder `addFlowLocationPattern` also works, though the ID may be derived from the file name and `base-path`. If multiple child flows depend on a stable parent name, declaring `id` explicitly makes refactoring less risky.

### 3.2. Registering with Java Configuration

`AbstractFlowConfiguration` provides the corresponding registry/executor builders:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;

@Configuration
public class InheritanceFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .addFlowLocation(
                        "/WEB-INF/flows/shared/shared-common-flow.xml",
                        "shared-common")
                .addFlowLocation(
                        "/WEB-INF/flows/checkout/checkout-flow.xml",
                        "checkout")
                .addFlowLocation(
                        "/WEB-INF/flows/registration/registration-flow.xml",
                        "registration")
                .build();
    }

    @Bean
    public FlowExecutor flowExecutor() {
        return getFlowExecutorBuilder(flowRegistry()).build();
    }
}
```

For HTTP, Spring MVC also needs `DispatcherServlet`, `FlowHandlerMapping`, `FlowHandlerAdapter`, and a view resolver. Those components connect URLs to `FlowExecutor`; they do not change how a parent is referenced by flow ID.

**Note:** Do not register the same resource twice via both an explicit `flow-location` and an overlapping pattern. Configurations with duplicate names or different IDs for the same file make troubleshooting hard, especially when a child flow references an unintended ID.

## 4. Marking a Parent Definition with abstract="true"

The **`shared-common-flow.xml`** file provides a shared cancellation policy. The `abstract` attribute sits on the root element of the **flow definition**:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      abstract="true">

    <end-state id="cancelled" />

    <global-transitions>
        <transition on="cancel" to="cancelled" />
    </global-transitions>
</flow>
```

This parent flow does not describe a complete business journey. It only supplies an `end-state` and `global-transitions` that multiple child flows can use. **`abstract="true"` protects against running the parent directly.** According to the Spring Web Flow documentation, attempting to execute an abstract flow causes a `FlowBuilderException`; the error may appear when the framework builds or launches the definition, depending on how it is invoked and how exceptions are handled.

### Why Must an Abstract Flow Still Be in the Registry?

The child flow's builder needs to look up the ID `shared-common` to pull elements from it. If you omit the parent from the registry solely because users shouldn't run it, building the child flow can fail. **Registered** means available to be referenced; **runnable** means able to launch an execution. These two concepts are distinct.

Do not misconfigure:

- `abstract="true"` on the **`<flow>`** element: correct for a Web Flow template.
- `id="shared-common"` on **`<webflow:flow-location>`**: only assigns the lookup name.
- `abstract="true"` on a Spring **`<bean>`**: a Spring BeanFactory mechanism; does not make a flow XML abstract.
- `<webflow:flow-registry parent="...">`: only affects lookup relationships between registries.

Marking a flow abstract does not replace authorization or HTTP protection. You still need proper URL mappings and Spring Security if flows manipulate sensitive data.

## 5. Child Flow Using parent="shared-common"

The **`checkout-flow.xml`** file inherits the template:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
        http://www.springframework.org/schema/webflow
        https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      parent="shared-common">

    <view-state id="enterAddress" view="checkout/address">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review" view="checkout/review">
        <transition on="back" to="enterAddress" />
        <transition on="confirm" to="finished" />
    </view-state>

    <end-state id="finished" />
</flow>
```

`checkout/address` and `checkout/review` are logical view IDs; the Spring MVC view resolver must be configured to locate the templates. The example focuses on states/transitions, so model binding, validation, order saving, and transactions are omitted.

When the builder constructs the `checkout` definition:

1. Reads `parent="shared-common"` from the child flow root.
2. Looks up the parent with ID `shared-common` in the registry.
3. Merges parent elements with child elements according to inheritance rules.
4. Keeps the child flow's `enterAddress`, `review`, and `finished` steps.
5. Adds `cancelled` and the global `cancel` transition from the parent into the child definition.

As a result, a request to **flow ID `checkout`** can trigger the `cancel` event in the appropriate view-states, even though the child XML source does not repeat the cancellation transition.

| Current State | Event | Outcome | Rule Source |
| --- | --- | --- | --- |
| `enterAddress` | `next` | `review` | Child |
| `enterAddress` | `cancel` | `cancelled` | Parent |
| `review` | `back` | `enterAddress` | Child |
| `review` | `confirm` | `finished` | Child |
| `review` | `cancel` | `cancelled` | Parent |

```mermaid
stateDiagram-v2
    [*] --> enterAddress: launch checkout
    enterAddress --> review: next
    review --> enterAddress: back
    review --> finished: confirm
    enterAddress --> cancelled: cancel inherited
    review --> cancelled: cancel inherited
    finished --> [*]
    cancelled --> [*]
```

In a view, a cancel button can fire the event using the name `_eventId_cancel`. The form action must preserve the **current execution key** supplied by Web Flow in the URL; never hardcode a static key yourself.

Conceptual example of Web Flow submission via Spring MVC:

```html
<!-- Replace CURRENT_FLOW_EXECUTION_URL with the URL provided by the view/Web Flow. -->
<form method="post" action="CURRENT_FLOW_EXECUTION_URL">
    <button type="submit" name="_eventId_next">Continue</button>
    <button type="submit" name="_eventId_cancel">Cancel</button>
</form>
```

In a real application, render the action URL using the syntax of your JSP/Thymeleaf/template engine rather than putting this literal placeholder into the page.

## 6. Build Order and When Errors Are Detected

Distinguish three points in time:

| Phase | Activity | Notes |
| --- | --- | --- |
| Registry registration | Associates `shared-common` with the parent file; associates `checkout` with the child file | Parent is still registered even though abstract |
| Building child flow | Builder locates parent and merges into the checkout definition | Missing ID or invalid XML can cause failure |
| Launch | Executor creates an execution from the checkout definition | Does not create a separate execution for the parent template |

Depending on configuration, the registry/holder may build definitions **on demand**. Therefore, a Spring context starting up cleanly does not necessarily prove all parent relationships are valid. When writing tests, request **building the child definition** rather than merely checking bean/ID names in the registry.

Conversely, trying to launch `shared-common` is wrong by design. It is not a way to check "whether the parent is registered"; to check registration you can call `registry.containsFlowDefinition("shared-common")`, and to verify the child builds cleanly call `registry.getFlowDefinition("checkout")`.


## 7. How Web Flow Merges Parent and Child

Flow inheritance is **not like Java `extends`**. In Java, a subclass can override a method to replace the parent method. In Spring Web Flow, elements in parent and child are **merged according to the definition language's rules**. New elements from the parent are added to the child; elements with matching type/key can be deeply merged.

### 7.1. Mergeable vs. Non-Mergeable

| Group | Element | Main Rule |
| --- | --- | --- |
| Mergeable | `flow` | Root flow is always merged |
| Mergeable | `view-state`, `action-state`, `decision-state`, `subflow-state`, `end-state` | Merged if same type and same `id` |
| Mergeable | `transition` | Matched by `on` or `on-exception` |
| Mergeable | `input`, `output`, `attribute` | Matched by `name` |
| Mergeable | `on-start`, `on-end`, `on-entry`, `on-exit`, `on-render` | Corresponding elements are merged |
| Non-mergeable | `evaluate`, `render`, `set` | Kept as separate actions; ordering may be adjusted during merge |
| Non-mergeable | `var`, `exception-handler`, `bean-import`, `persistence-context` | Kept intact as independent elements |

This list covers the major elements; for edge cases, consult the full table in *Inheritance Algorithm* in the Spring Web Flow documentation.

**Duplicate state ID example:** If the parent has `<view-state id="review">` and the child also has `<view-state id="review">`, Web Flow applies the merge algorithm. It **does not automatically wipe out the parent state** and replace it with the child configuration. If you want an independent child state, it is usually better to use a different ID or design templates to avoid unintended collisions.

**Duplicate transition example:** If both parent and child declare `<transition on="cancel">`, the two transitions have matching keys and can be merged according to specific rules. Do not treat this as a way to "redefine to disable the parent transition." Always test the state machine with real events.

### 7.2. Action Ordering Can Matter

The documentation explains: many unmatched parent elements are added **after** child elements, whereas certain actions like `evaluate`, `render`, and `set` may be placed **before** them so the child can consume data created by the parent.

For example, if the parent attaches an action that creates `flowScope.auditContext` and the child uses that value to choose a screen, check the merge order / execution sequence instead of reading only the child XML.

Actions with side effects—such as placing orders, charging payments, or sending emails—are poorly suited to blindly attaching to a template used by every child. Let business services manage idempotency/transactions and test the relevant execution paths.

## 8. Inheriting from Multiple Parent Flows

Flow-level inheritance allows **multiple parents**, separated by commas in the `parent` attribute:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      parent="shared-cancel, shared-error-handling">

    <!-- Child flow's own states -->
</flow>
```

Both `shared-cancel` and `shared-error-handling` must have resolvable definitions. The algorithm applies parents **in list order**: it merges the first parent, uses that result as the child for merging the second parent, and so on.

```mermaid
flowchart LR
    A["Child checkout"] --> B["Merge shared-cancel"]
    B --> C["Intermediate definition"]
    C --> D["Merge shared-error-handling"]
    D --> E["Final checkout definition"]
```

This makes it possible to build small, focused templates, but also introduces risks if multiple parents share the same state IDs or transition events. Do not assume the last parent will simply "override" earlier ones. When using multiple parents, test the child flow's actual states and global transitions.

You can create one parent holding only cancel transitions and another holding exception handlers. If multiple flows reuse both, explicitly declare the two IDs in a consistent order across children.

## 9. Parent Resource Paths Can Shift Context

The Spring Web Flow documentation notes that when a parent flow is merged into a child, **relative paths** inside the parent may be interpreted **relative to the child's directory**. If the two flows live in different directories, a view or resource from the parent may no longer be found at the expected place.

Consider this example:

```xml
<!-- File /WEB-INF/flows/shared/shared-common-flow.xml -->
<view-state id="genericFailure" view="failure" />
```

If the `failure` view is a file located next to the parent, but the child resides in `/WEB-INF/flows/checkout/`, Web Flow may look up the resource relative to the child after merging. Depending on resolver configuration, the error manifests as a missing view at render time.

Ways to mitigate this risk:

1. Use **absolute** paths for external resources in a parent flow when necessary.
2. Use logical view IDs with stable conventions when the view resolver does not depend on file location.
3. Test the same template with at least two child flows placed in different directories.
4. Avoid relative `../` paths in a parent when directory layouts may change.

This is a build and resource-resolution concern, **unrelated to execution keys** or data in `flowScope`.

## 10. Distinguishing Types of "Parent" Relationships

### 10.1. Flow Inheritance vs. State Inheritance

State-level inheritance uses the syntax `parent="flow-id#state-id"` on a child state:

```xml
<view-state id="shippingAddress"
            parent="shared-form#baseAddress"
            view="checkout/address">
    <!-- Specific configuration for shippingAddress -->
</view-state>
```

Here, `shared-form` is a registered flow ID; `baseAddress` is the ID of **one view-state** in that flow. Both states must be of the same type—for instance, a `view-state` can only inherit from a `view-state`. Unlike flow-level inheritance, **a state can have only one parent state**.

| Property | Flow-Level Inheritance | State-Level Inheritance |
| --- | --- | --- |
| Placed on | Root `<flow>` | Appropriate `<view-state>`, `<action-state>`, etc. |
| Value | Flow IDs | `flowId#stateId` |
| Number of parents | Multiple parents allowed | One parent |
| Merge scope | Entire flow definition | Only that specific state |
| Additional requirement | Parent flow registered | Parent flow registered and same state type |

### 10.2. Flow Inheritance vs. FlowDefinitionRegistry Hierarchy

A registry also has a `parent` attribute, but its meaning is completely different:

```xml
<webflow:flow-registry id="sharedFlowRegistry">
    <webflow:flow-location
        id="shared-common"
        path="/WEB-INF/flows/shared/shared-common-flow.xml" />
</webflow:flow-registry>

<webflow:flow-registry
    id="checkoutRegistry"
    parent="sharedFlowRegistry">
    <webflow:flow-location
        id="checkout"
        path="/WEB-INF/flows/checkout/checkout-flow.xml" />
</webflow:flow-registry>
```

This is a **registry hierarchy**: when the child registry cannot find an ID, it can delegate lookup to its parent registry. This relationship **does not automatically merge definitions**. To inherit elements from `shared-common`, `checkout-flow.xml` still needs `<flow parent="shared-common">`.

In the lesson's initial example, both parent and child were registered in the **same registry** for simplicity. In multi-module projects, a registry hierarchy helps share definitions more broadly, though you must verify which ID is actually resolved.

### 10.3. Flow Inheritance vs. Subflows

A `subflow-state` invokes another flow **at runtime**:

```xml
<subflow-state id="chooseAddress" subflow="address">
    <transition on="selected" to="review" />
    <transition on="cancelled" to="enterAddress" />
</subflow-state>
```

A subflow has inputs/outputs, a nested flow session, and a returned outcome. Inheritance only **merges configuration when building the definition**. A child inheriting the global `cancel` transition does not mean it calls a `shared-common` subflow.

| Question | Inheritance | Subflow |
| --- | --- | --- |
| What is reused? | Definition configuration: states, transitions, handlers | A sub-process with runtime execution behavior |
| When applied? | When building the flow | When execution reaches `subflow-state` |
| Launches a child flow? | No | Yes, within the current conversation |
| Exchanges input/output? | No dedicated subflow call contract | Can use `input`/`output` |
| When appropriate? | Cancel rules, error handling, shared states | Address selection, login, a payment step |

### 10.4. Spring Framework Bean Inheritance

`<bean parent="...">` and `<bean abstract="true">` are **Spring bean definition inheritance** syntax. They help reuse BeanFactory properties and do not participate directly in Web Flow's state/transition merge algorithm. The two systems share similar attribute names but do not replace each other.

## 11. Testing Abstract Parents and Child Flows

### 11.1. Testing the Registry and Child Buildability

In a Spring test context that can load `/WEB-INF/flows/...` resources, you can write:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.test.context.junit.jupiter.web.SpringJUnitWebConfig;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;

@SpringJUnitWebConfig(classes = InheritanceFlowConfig.class)
class FlowInheritanceRegistryTest {

    @Autowired
    private FlowDefinitionRegistry registry;

    @Test
    void knowsParentAndChildIds() {
        assertTrue(registry.containsFlowDefinition("shared-common"));
        assertTrue(registry.containsFlowDefinition("checkout"));
    }

    @Test
    void canBuildChildDefinition() {
        assertEquals(
                "checkout",
                registry.getFlowDefinition("checkout").getId());
    }
}
```

The first test checks ID registration. The second test **forces Web Flow to build the child definition**, thereby catching broken XML or parent lookups. These do not yet verify that the cancel transition works from view-states; execution tests are still needed.

**Do not write a test asserting that launching `shared-common` succeeds.** If verifying `abstract`, write an integration test attempting to launch the parent and assert that the system rejects it with a `FlowBuilderException` cause or the appropriate wrapper exception for your version.

### 11.2. Testing Inherited Transition Behavior

Instead of testing only the registry, use Spring Web Flow testing support (such as `AbstractXmlFlowExecutionTests`, if compatible with your version) or integration tests to launch `checkout` and fire events.

Valuable test paths include:

1. Launch `checkout` → initial state is `enterAddress`.
2. In `enterAddress`, send `next` event → `review`.
3. In `review`, send `back` event → `enterAddress`.
4. In `enterAddress`, send `cancel` event → ends at `cancelled`.
5. In `review`, send `cancel` event → also ends at `cancelled`.
6. Create another flow `registration` inheriting the same parent → `cancel` event works in the corresponding views.
7. If using multiple parents, verify action ordering and duplicate event handling.

State machine tests do not guarantee every view renders properly. For Spring MVC applications, also test URL routing, view resolvers, session timeout, and real event handling in HTTP requests.

### 11.3. Diagnostic Table

| Symptom | Common Cause | Check |
| --- | --- | --- |
| Child flow reports missing parent | Parent XML not registered, or ID does not match `parent` | `flow-location id`, registry, and XML root |
| Cannot run parent flow | Parent has `abstract="true"` | Intentional behavior; use child's URL |
| `cancel` event does not work in child | Forgot `parent` or unexpected merge | Child XML source and global transitions |
| Unexpected state/action after inheritance | Duplicate ID/key triggered merge | Mergeable vs. non-mergeable table |
| Parent action runs before child action | Action merge order | `on-start`, `evaluate`, and side effects |
| View from parent returns not found | Relative resource path shifted by child | Use absolute paths, check resolver |
| URL `/checkout` does not reach flow | Missing `FlowHandlerMapping`/`FlowHandlerAdapter` | MVC wiring and registry ID |
| Child form loses data between requests | Wrong execution/session/repository or scope | `FlowExecutionRepository`, `flowScope` |
| Flow runs but validation blocks step change | Binder/validator reported errors | Inspect form/model/transition, not the registry |

## 12. Key Principles When Designing Templates

**Define templates with clear responsibilities.** Parent flows fit global transitions, shared handlers, and genuinely reusable states. An overly large template makes merge behavior hard to predict in children.

**Keep parent IDs stable.** Use explicit `id` values; do not let file renames break a `parent` contract referenced by many flows.

**Mark abstract right in the parent XML.** The `abstract="true"` flag expresses that it must not be launched directly. Register the parent in the registry so builders can still look it up.

**Avoid treating merge as override.** When states, transitions, or inputs share the same keys, Web Flow may merge their contents; test rather than assuming the child replaces the entire parent.

**Control resource paths and action ordering.** Parents used across different directories should avoid fragile relative paths. Inherited actions can be placed before child actions.

**Pick the right tool for the problem.** Reusing XML definitions → inheritance; a process with its own execution → subflow; shared business logic → Spring service; session/draft recovery → repository and persistence, not `abstract`.

### Self-Practice Questions

1. Why can `<flow parent="shared-common">` still fail even when the parent XML file exists?
2. Is `abstract="true"` placed on `<flow>` or `<webflow:flow-location>`? Why?
3. An abstract parent cannot be launched, so why must it still be registered in the registry?
4. How does `parent="shared-cancel, shared-error-handling"` differ algorithmically from `parent="shared-cancel"`?
5. When both child and parent have `view-state id="review"`, does Web Flow override the entire configuration?
6. When should you use `flowId#stateId` instead of root `<flow parent="flowId">`?
7. Does `<webflow:flow-registry parent="...">` automatically make child flows inherit parent definitions?
8. Is calling `<subflow-state subflow="address">` equivalent to inheriting the `address` flow?
9. Why might a relative view path in a parent template fail when the child is in another directory?
10. Is testing `containsFlowDefinition("shared-common")` sufficient to prove the `cancel` event works in the child?

## References

- [Spring Web Flow 3.0.x Reference Guide — Flow Inheritance](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_flow_inheritance)
- [Spring Web Flow 3.0.x Reference Guide — Abstract Flows](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_abstract_flows)
- [Spring Web Flow 3.0.x Reference Guide — Inheritance Algorithm](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_inheritance_algorithm)
- [Spring Web Flow 3.0.x Reference Guide — Flow Registry Options](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_flow_registry_options)
- [Spring Web Flow source — Inheritance parent sample](https://github.com/spring-projects/spring-webflow/blob/main/spring-webflow/src/test/java/org/springframework/webflow/engine/model/builder/xml/flow-inheritance-parent.xml)

These examples focus on definition inheritance architecture in Spring Web Flow 3.0.x. When implementing in production, cross-check your Spring Web Flow/Spring Framework versions, view resolvers, and execution repository configuration, then test with realistic data and HTTP requests.
