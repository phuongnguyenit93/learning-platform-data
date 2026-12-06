# Inheriting a State from a flow#state Identifier

## 1. Reusing One State Without Inheriting the Entire Flow

In **Spring Web Flow** (`SPRING_WEB_FLOW`), a multi-step journey is described using states, events, transitions, and subflows. A flow can contain multiple `view-state`, `action-state`, or `decision-state` elements. When multiple flows need to reuse the **configuration of one specific state**, you can use **state-level inheritance**.

For example, two processes both need an address entry step:

- `checkout` needs a shipping address.
- `registration` needs a contact address.
- Both forms have fields for recipient name, street, and postal code; the same binding rules, the same Cancel button, and the same entry actions.
- After entering the address, each flow transitions to a different state.

When you only want to reuse the configuration of **one state**, inheriting the entire parent flow is too broad. Spring Web Flow allows a child state to reference a parent state directly using this syntax:

```xml
<view-state id="shippingAddress"
            parent="shared-address#addressForm" />
```

The string `shared-address#addressForm` has two parts:

- `shared-address`: the **flow ID** of the flow containing the parent state, registered in `FlowDefinitionRegistry`.
- `addressForm`: the **state ID** of the parent state inside that flow.
- The `#` character separates the flow ID and the state ID.

The child state is **merged** with the parent state to produce the state configuration used in the child flow. Only the referenced state is inherited; other states and flow-level elements do not automatically come along.

> **Goal:** Use `flowId#stateId` when you want to extend and merge a single state. Flow-level inheritance uses `parent` on the root `<flow>` element to merge the configuration of the entire flow; state-level inheritance places `parent` directly on the state element.

This lesson belongs to the **Definition Inheritance** chapter of the `SPRING_WEB_FLOW` module. It focuses on reference syntax, registry requirements, state types, merging, model/binding/validation, view resources, testing, and distinguishing it from flow inheritance and subflows.

### After this lesson, you will be able to

1. Read and write `parent="flowId#stateId"` accurately.
2. Register the flow containing the parent state so child flows can look it up.
3. Choose valid same-type parent/child state pairs.
4. Build a template state shared across multiple flows while keeping child-specific transitions.
5. Understand what data is merged and what belongs to the flow level and must be redeclared.
6. Test inherited states, diagnose reference errors, and manage view/resource paths.

## 2. Where Does State-Level Inheritance Operate?

```mermaid
flowchart TD
    R["FlowDefinitionRegistry"]
    P["Flow shared-address\nID: shared-address"]
    PS["Parent state\naddressForm"]
    C1["Flow checkout\nID: checkout"]
    C1S["Child state\nshippingAddress"]
    C2["Flow registration\nID: registration"]
    C2S["Child state\ncontactAddress"]
    X1["FlowExecution checkout"]
    X2["FlowExecution registration"]

    R --> P
    R --> C1
    R --> C2
    P --> PS
    PS -. "merge via parent=shared-address#addressForm" .-> C1S
    PS -. "merge via parent=shared-address#addressForm" .-> C2S
    C1 --> C1S
    C2 --> C2S
    C1 --> X1
    C2 --> X2
```

The registry must be able to look up the `shared-address` flow. In the `checkout` definition, the `shippingAddress` state pulls only the configuration of `addressForm`. In the `registration` definition, `contactAddress` can pull from that same state.

Each flow execution remains independent:

- `checkout` has state ID `shippingAddress` and its own model for that checkout session.
- `registration` has state ID `contactAddress` and its own model for that registration session.
- Both can share binders, hooks, or transitions declared on the parent state.
- There is no shared execution between two users or between two flows just because they inherit the same state.

### 2.1. The State ID Still Belongs to the Child Flow

Example:

```xml
<view-state id="shippingAddress"
            parent="shared-address#addressForm" />
```

When the `checkout` flow runs, the active state ID is `shippingAddress`, not `addressForm`. `addressForm` is only the source state name used by the builder to locate the parent configuration.

This matters when:

- Writing transitions from other states to `shippingAddress`.
- Asserting the current state in flow execution tests.
- Reading logs and diagnosing state ID errors.
- Referencing the state ID in other parts of the child flow configuration.

### 2.2. The Parent Flow Must Be Registered

`parent` does not take an XML file path or a Spring bean name. It takes a **flow ID in the registry**. Therefore, the file containing the parent state must be registered, just like any other flow definition.

If the registry derives IDs automatically from filenames, verify that ID. To keep configurations readable and resilient to file renames, the examples in this lesson use the explicit ID `shared-address`.

## 3. The flowId#stateId Syntax and Its Limits

General syntax:

```xml
<state-element id="child-state"
               parent="registered-flow-id#parent-state-id">
    <!-- Additional configuration for the child state -->
</state-element>
```

Important rules:

1. **A child state can have only one parent state.** Do not declare a comma-separated list of multiple parent states.
2. **Both states must be of the same type.** A `view-state` inherits from a `view-state`; an `action-state` inherits from an `action-state`.
3. The flow containing the parent state must be resolvable via the active registry.
4. The parent's state ID is resolved inside the parent flow; the child state keeps its own ID in the child flow.
5. Inheritance produces a merged state inside the child definition; it does not call the parent flow as a subflow.

| Child State | Valid Parent Reference by Type | Mismatched-Type Parent Reference |
| --- | --- | --- |
| `view-state` | `common#addressForm` pointing to a `view-state` | `common#finished` if `finished` is an `end-state` |
| `action-state` | `common#loadProfile` pointing to an `action-state` | `common#reviewPage` if it is a `view-state` |
| `decision-state` | `common#routeEligibility` pointing to a `decision-state` | `common#cancelled` if it is an `end-state` |
| `subflow-state` | `common#collectAddress` pointing to a `subflow-state` | `common#reviewPage` if it is a `view-state` |
| `end-state` | `common#completed` pointing to an `end-state` | `common#saveOrder` if it is an `action-state` |

This table illustrates the **same state type** rule. When applying it, verify both the exact ID and the element type in the parent XML.

### 3.1. Do Not Confuse with parent on the Root Flow

Flow-level inheritance:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      parent="common-transitions">
    <!-- Child flow states -->
</flow>
```

State-level inheritance:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <view-state id="shippingAddress"
                parent="shared-address#addressForm" />
</flow>
```

In the second example, the `parent` attribute sits on `view-state`. You do not need to put `parent="shared-address"` on the root `<flow>` just to inherit one state.

## 4. Comparing Flow Inheritance, State Inheritance, and Subflows

| Criterion | Flow-Level Inheritance | State-Level Inheritance | Subflow |
| --- | --- | --- | --- |
| Syntax | `<flow parent="common">` | `<view-state parent="common#baseView">` | `<subflow-state subflow="address">` |
| Reuse scope | Entire flow definition | One specific state | A running sub-process |
| Number of parents | Multiple parent flows allowed | One parent state | One subflow invoked per `subflow-state` |
| Timing | When building the flow definition | When building the flow definition | When execution enters `subflow-state` |
| Creates a child flow session? | No | No | Yes |
| Input/output contract | Not a subflow call contract | Not a subflow call contract | Can pass `input` and receive `output` |
| Best suited for | Global transitions, exception handlers, flow-wide shared states | A form/state extended across multiple flows | A sub-journey with its own lifecycle and outcome |

**Selection examples:**

- Multiple flows share a global `cancel` transition and common exception handlers: flow-level inheritance.
- Multiple flows share an address form with the same binder and hooks, but different next transitions: state-level inheritance.
- Multiple flows need a multi-screen address verification process returning an `addressVerified` outcome: subflow.

State-level inheritance does not replace flow-level inheritance. It addresses a **more localized** reuse need.

## 5. Registering the Parent Flow in FlowDefinitionRegistry

Suppose there are three files:

```text
WEB-INF/flows/
├── shared/
│   └── address-template.xml
├── checkout/
│   └── checkout-flow.xml
└── registration/
    └── registration-flow.xml
```

In Spring XML, register the parent flow and child flows:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        path="/WEB-INF/flows/shared/address-template.xml"
        id="shared-address" />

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

The `id="shared-address"` value is the ID used by the child in `parent`. If the ID is omitted, Web Flow can infer an ID from the filename and base-path configuration; in that case, make sure the child references the exact inferred name.

Equivalent Java configuration:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.webflow.config.AbstractFlowConfiguration;
import org.springframework.webflow.definition.registry.FlowDefinitionRegistry;
import org.springframework.webflow.executor.FlowExecutor;

@Configuration
public class CheckoutFlowConfig extends AbstractFlowConfiguration {

    @Bean
    public FlowDefinitionRegistry flowRegistry() {
        return getFlowDefinitionRegistryBuilder()
                .addFlowLocation(
                    "/WEB-INF/flows/shared/address-template.xml",
                    "shared-address")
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

This is a builder example for registry/executor; a production application also needs Spring MVC integration and a view resolver. The key point for state inheritance is that **the parent flow is registered for lookup**, not for the executor to launch the parent before the child.

### 5.1. Can a Registry Hierarchy Be Used?

Spring Web Flow supports parent/child registries. If the child's registry can resolve the parent flow through a parent registry, that relationship can serve definition lookup. However, for clarity, the basic example registers both parent and child in the same registry.

Do not confuse:

- `<webflow:flow-registry parent="sharedRegistry">`: a lookup relationship between registries.
- `parent="shared-address#addressForm"`: a reference to a state inside a flow definition.

A registry hierarchy does not create state inheritance automatically; the child state still needs `flowId#stateId`.

## 6. Creating a Parent Flow Containing the Template State

Example `address-template.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      abstract="true">

    <var name="addressDraft"
         class="com.example.address.AddressDraft" />

    <view-state id="addressForm"
                view="/WEB-INF/views/shared/addressForm.jsp"
                model="addressDraft">

        <binder>
            <binding property="recipientName" required="true" />
            <binding property="street" required="true" />
            <binding property="postalCode" required="true" />
        </binder>

        <transition on="cancel"
                    to="cancelled"
                    bind="false" />
    </view-state>

    <!-- This end-state keeps the template flow self-consistent.
         The child flow still must declare its own end-state. -->
    <end-state id="cancelled" />
</flow>
```

The parent flow is marked `abstract="true"` because it serves only as a template and should not be launched as a standalone journey. Attempting to run an abstract flow causes Web Flow to report a `FlowBuilderException`.

The parent state `addressForm` provides:

- Shared view `/WEB-INF/views/shared/addressForm.jsp`.
- Model name `addressDraft`.
- A binder requiring recipient name, street, and postal code fields.
- A `cancel` transition that does not bind the form, allowing users to cancel even when entered data is invalid.

**Important note:** Flow-level inheritance is not used here. Flow-level elements such as `<var>` and `<end-state>` from the parent are **not automatically copied** just because a child state references `addressForm`. The child flow must declare the model variable and target states it needs.

In the example, the parent declares `<var name="addressDraft">` to express the template's contract. Each child flow also declares its own `addressDraft` in its execution. No model object is shared across executions.

## 7. Child Flow Inherits the State and Adds Its Own Transitions

File `checkout-flow.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="addressDraft"
         class="com.example.address.AddressDraft" />

    <view-state id="shippingAddress"
                parent="shared-address#addressForm">
        <transition on="continue" to="reviewShipping" />
    </view-state>

    <view-state id="reviewShipping"
                view="checkout/reviewShipping">
        <transition on="back"
                    to="shippingAddress"
                    validate="false" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
    <end-state id="cancelled" />
</flow>
```

The `shippingAddress` state gets its merged configuration from `shared-address#addressForm`. It uses the view, model, and binder from the parent, while adding a `continue` transition to `reviewShipping`.

The child declares its own `end-state id="cancelled"` because state inheritance does not carry over end-states from the parent flow. The inherited `cancel` transition targets `cancelled`, so that target must exist in the child definition.

### 7.1. A Second Flow Also Using the Same Parent State

File `registration-flow.xml` can use the same template:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="addressDraft"
         class="com.example.address.AddressDraft" />

    <view-state id="contactAddress"
                parent="shared-address#addressForm">
        <transition on="continue" to="reviewRegistration" />
    </view-state>

    <view-state id="reviewRegistration"
                view="registration/review">
        <transition on="back"
                    to="contactAddress"
                    validate="false" />
        <transition on="submit" to="registered" />
    </view-state>

    <end-state id="registered" />
    <end-state id="cancelled" />
</flow>
```

The same parent state produces two child states with different IDs:

| Flow | Child State ID | Parent Reference | Specific Transition |
| --- | --- | --- | --- |
| `checkout` | `shippingAddress` | `shared-address#addressForm` | `continue → reviewShipping` |
| `registration` | `contactAddress` | `shared-address#addressForm` | `continue → reviewRegistration` |

As a result, the form and binder are reused, while each flow retains its own business path and next state.

### 7.2. Paths After Merging

```mermaid
flowchart TD
    P["Parent: shared-address#addressForm"]
    P --> V["View + model + binder"]
    P --> C["Transition cancel → cancelled"]
    V -. "merge" .-> S["Child checkout: shippingAddress"]
    V -. "merge" .-> R["Child registration: contactAddress"]
    C -. "merge" .-> S
    C -. "merge" .-> R
    S -->|"continue"| SR["reviewShipping"]
    R -->|"continue"| RR["reviewRegistration"]
```

This shows the resulting configuration conceptually. The parent state does not become a separate runtime state sitting in front of the child state; it is a **configuration source** for the child state.

## 8. What Is Inherited and What Is Not?

This section is essential to avoid expecting too much from `parent`.

### 8.1. Merged at the State Level

Depending on the state type, merged content can include child elements such as:

- Applicable state attributes, e.g., `view` and `model` for a `view-state`.
- The binder and bindings used in the view-state.
- Transitions.
- `on-entry`, `on-exit`, and `on-render`.
- Actions/conditions declared inside the state according to the corresponding element merge rules.

A parent state can provide common behavior, and the child state adds its own behavior. The final definition is assembled by the builder from both sides.

### 8.2. Not Inherited Just Because a State Has a Parent

State-level inheritance **does not mean** the entire parent flow is copied into the child. The following belong to the flow level and must be declared by the child—or inherited via flow-level inheritance if that is the actual intent:

| Flow-Level Element | Carried Over Automatically by State-Level Inheritance? | How to Handle |
| --- | --- | --- |
| `<var>` | No | Declare the flow variable in the child |
| `<input>` | No | Declare the input contract in the child |
| `<output>` | No | Declare the output on the child's end-state |
| `<end-state>` outside the inherited state | No | Declare the target in the child |
| `<global-transitions>` | No | Declare in the child or use flow-level inheritance |
| Flow-level `<exception-handler>` | No | Declare in the child or inherit at the flow level |
| Flow-level `<persistence-context>` | No | Configure in the flow that uses it |

For example, if the parent state has a transition `cancel → cancelled`, the child must declare its own `cancelled` end-state. If the child lacks that target, the definition may fail to build validly.

### 8.3. Model Data Is Not Shared Between Flows

Two flows can share the `AddressDraft` class and the variable name `addressDraft`, yet each execution creates its own object. State inheritance does not share a Java instance between `checkout` and `registration`.

If you need to share data across multiple flows/subflows within the **same conversation**, look at input/output mappings or `conversationScope` as appropriate. If you need long-lived draft storage, use a service/database.

## 9. Merge Rules and Handling Key Collisions

Spring Web Flow does not treat inheritance as **replacing the entire parent state with the child state**. Parent and child are merged according to the flow definition language's algorithm.

### 9.1. Key Mergeable Elements

| Element | Merge Key in Web Flow Documentation |
| --- | --- |
| `view-state`, `action-state`, `decision-state`, `subflow-state`, `end-state` | `id` when merging within a flow definition |
| `transition` | `on` and `on-exception` |
| `input`, `output`, `attribute` | `name` |
| `on-entry`, `on-exit`, `on-render`, `on-start`, `on-end` | Merged according to the element type's rules |
| `if` | `test` |

With state-level inheritance, the child explicitly points to the parent state via `flowId#stateId`; the contents of the two states are then merged according to the corresponding element rules.

### 9.2. Same Event Does Not Mean Child Overrides Parent

Suppose the parent has:

```xml
<transition on="cancel" to="cancelled" />
```

And the child also declares:

```xml
<transition on="cancel" to="returnToCart" />
```

Do not expect the child's transition to automatically **replace** the parent's transition completely. Transitions are mergeable by event key; the outcome can be a merged configuration rather than a Java-style override. If two targets conflict, redesign or verify the exact result with a flow test.

Best practices:

- Parent provides shared events with stable meaning, such as `cancel`.
- Child adds specific events, such as `continue` or `saveDraft`.
- If the same event requires different behavior, avoid putting that transition in the shared parent state; split templates or delegate to a context-configured service/policy.
- Verify that every transition target after merging exists in the child flow.

### 9.3. Actions and Execution Order

Actions such as `evaluate`, `render`, and `set` are categorized as non-mergeable in the documentation's algorithm; they are kept as separate elements. During flow merging, actions from a parent are in some cases placed first so the child can use results produced by the parent.

Therefore, if a parent state has `on-entry` or `on-render` containing actions, the child may receive that additional behavior. Test the execution order and invocation count, especially when actions have side effects. Do not put order creation, payment, or email-sending operations inside a template state unless all children share the same business semantics.

## 10. Designing a Parent State for Forms, Binding, and Validation

State-level inheritance works well when flows share an **identical form contract**. For example, an `AddressDraft` can be used in both checkout and registration.

### 10.1. Keep the Model Contract Stable

The parent state should rely on stable properties of the model:

```java
package com.example.address;

import java.io.Serializable;

public class AddressDraft implements Serializable {
    private static final long serialVersionUID = 1L;

    private String recipientName;
    private String street;
    private String postalCode;

    public String getRecipientName() {
        return recipientName;
    }

    public void setRecipientName(String recipientName) {
        this.recipientName = recipientName;
    }

    public String getStreet() {
        return street;
    }

    public void setStreet(String street) {
        this.street = street;
    }

    public String getPostalCode() {
        return postalCode;
    }

    public void setPostalCode(String postalCode) {
        this.postalCode = postalCode;
    }
}
```

Each child flow declares its own `AddressDraft` in flow scope. The parent state uses `model="addressDraft"` and binders for shared fields. If one child needs extra fields, extend the model or handle them in the child's own state/service; do not make the parent depend on a field that exists in only one child.

### 10.2. Binding Does Not Replace Business Validation

`<binding required="true"/>` configures field binding; it does not replace all business checks, such as whether an address lies inside a delivery zone or whether a postal code matches the selected country.

A transition can invoke a validator or model method:

```xml
<transition on="continue" to="reviewShipping">
    <evaluate expression="addressValidator.validate(addressDraft, messageContext)" />
</transition>
```

If validation fails, the validator must record appropriate messages into `messageContext` per Web Flow's contract so the flow keeps the user on the view and displays messages. In the main example, the parent state only uses basic binding; if children have different rules, place specialized validation on child transitions or use an appropriate policy/validator.

### 10.3. Avoid Binding the Child to a Nonexistent Target State

A shared parent state should avoid transitions pointing to states specific to a single flow. For example, `continue → reviewShipping` cannot be reused verbatim for registration, since that flow has `reviewRegistration`.

The solution in this lesson: the parent provides only `cancel → cancelled`, while each child adds `continue` with its own target. This keeps the template small and reusable.

## 11. View IDs and Resource Paths in Inherited States

The Spring Web Flow documentation warns: **relative resource paths in a parent can be resolved relative to the child flow after merging**. If parent and child reside in different directories, a relative view or resource may point to the wrong place.

For example, suppose a parent state has:

```xml
<view-state id="addressForm"
            view="addressForm.jsp" />
```

When used from a child flow in the `checkout` folder, the view resolver may resolve the relative path against the child flow's location. Therefore, a parent template should use absolute paths for external resources:

```xml
<view-state id="addressForm"
            view="/WEB-INF/views/shared/addressForm.jsp" />
```

How to choose:

- **Truly shared view:** let the parent specify a stable absolute or logical view ID.
- **Different views per child:** consider splitting into separate parent states or using view composition at the JSP/Thymeleaf layer; do not assume every view attribute overrides like in Java.
- **CSS/JavaScript resources:** use stable URL/static-resource conventions, checking base path and context path.
- **View resolver:** test with real URLs and inspect logs when a view fails to resolve.

In state-level inheritance, the view ID remains an attribute of the merged view-state. The child state ID and the view ID can differ; template filenames do not have to match `id`.

## 12. Testing State Inheritance

An XML flow inheriting a state must be tested for **parent lookup**, **building the child definition**, and **post-merge behavior**.

### 12.1. Registering Parent Resources in Tests

Spring Web Flow provides `AbstractXmlFlowExecutionTests` for XML flows. When the flow under test has a state inheriting from another flow, the documentation requires overriding `getModelResources(...)` to return the resources containing the parent flow.

Example test skeleton:

```java
import org.springframework.webflow.test.execution.AbstractXmlFlowExecutionTests;
import org.springframework.webflow.config.FlowDefinitionResource;
import org.springframework.webflow.config.FlowDefinitionResourceFactory;

public class CheckoutFlowExecutionTests
        extends AbstractXmlFlowExecutionTests {

    @Override
    protected FlowDefinitionResource getResource(
            FlowDefinitionResourceFactory resourceFactory) {
        return resourceFactory.createFileResource(
            "src/main/webapp/WEB-INF/flows/checkout/checkout-flow.xml");
    }

    @Override
    protected FlowDefinitionResource[] getModelResources(
            FlowDefinitionResourceFactory resourceFactory) {
        return new FlowDefinitionResource[] {
            resourceFactory.createFileResource(
                "src/main/webapp/WEB-INF/flows/shared/address-template.xml")
        };
    }
}
```

`getResource(...)` returns the child flow under test. `getModelResources(...)` provides the flow containing the parent state so the builder can resolve `shared-address#addressForm`. If there are multiple parent flow/state resources, return all required resources.

If testing with a real Spring registry instead of standalone XML test fixtures, ensure the registry registers both parent and child.

### 12.2. Testing Inherited Events

Since the parent state declares `cancel`, the child flow must handle this event:

```java
public void testCancelFromInheritedAddressState() {
    setCurrentState("shippingAddress");

    MockExternalContext context = new MockExternalContext();
    context.setEventId("cancel");

    resumeFlow(context);

    assertFlowExecutionEnded();
    assertFlowExecutionOutcomeEquals("cancelled");
}
```

This test verifies that the `cancel` transition coming from the parent state is present in the child state after merging. The child flow must have `end-state id="cancelled"`.

### 12.3. Testing Child-Specific Transitions

```java
public void testContinueFromShippingAddress() {
    setCurrentState("shippingAddress");

    getFlowScope().put("addressDraft", createValidAddressDraft());

    MockExternalContext context = new MockExternalContext();
    context.setEventId("continue");

    resumeFlow(context);

    assertCurrentStateEquals("reviewShipping");
}
```

`createValidAddressDraft()` is a test helper that must be defined in the test class. This test confirms that the transition added by the child works alongside the inherited state configuration.

### 12.4. Testing the Binder and Model

In addition to transitions, verify:

- The child declares the `addressDraft` model variable properly.
- Field binders from the parent apply in the child state.
- Missing required fields report errors per validation configuration.
- When the form is valid, the `continue` event goes to the child's own target state.
- The `cancel` event can run even when the form is invalid because the parent transition uses `bind="false"`.
- The second child `contactAddress` also uses the binder/view as expected.
- The parent state does not accidentally make the child depend on a bean/model that exists only in the parent flow.

### 12.5. Testing Reference Errors

Error cases worth covering:

1. Unregistering the `shared-address` flow.
2. Changing the registry ID without updating `parent`.
3. Renaming state ID `addressForm` in the parent while the child still references the old name.
4. A child `view-state` referencing a parent `action-state`.
5. A parent state having a transition pointing to an end-state not declared in the child.
6. A parent view using a relative resource path while the child resides in another folder.
7. Two transitions sharing the same event key creating an unexpected merge configuration.

Do not merely assert that the context starts up; ask the builder to construct the **child flow definition** and fire key events.

## 13. Common Errors and Diagnosis

| Symptom | Possible Cause | Check |
| --- | --- | --- |
| Parent flow not found | Flow ID not registered or child reference is wrong | `flow-location id`, `parent`, registry hierarchy |
| Parent state not found | Wrong state ID or not in the specified flow | `flowId#stateId` and parent state IDs |
| Definition build error | Parent/child states have different types or invalid XML | Element types, XSD, builder exception |
| Child state lacks expected binder | Parent state not merged or child uses a different model name | Parent reference, model name, binder |
| `cancel` event does not work | Parent transition missing from merged state or event not fired properly | View submit event, parent transition, current state |
| `cancelled` not found | Child lacks target end-state | Child flow's states |
| Child resolves wrong view | Parent's relative path resolved against child | View ID, base path, view resolver |
| Child transitions duplicated/confusing | Parent and child both declare the event key | Merge on `on`/`on-exception`, test state |
| Model data missing | Assumed `<var>` in parent is inherited | Variable declaration in child and scope |
| Parent flow accessed directly | Parent template not marked abstract | `abstract="true"` and URL mappings |
| Test fails to build child | Forgot to supply parent model resource | `getModelResources(...)` |
| Two children unexpectedly share data | Mutable object placed in a singleton Spring bean | Flow variables/scope and service design |

### 13.1. Debugging Order

1. Check whether the **flow ID** before `#` matches the registry ID.
2. Check whether the **state ID** after `#` exists in that exact parent flow.
3. Compare parent and child state types.
4. Rebuild the child definition and read the merge error cause.
5. Confirm the child declares flow-level variables, end-states, and transition targets itself.
6. Inspect post-merge view/resource paths.
7. Run event tests for both inherited behavior and child-added behavior.

Do not tweak the flow executor or HTTP adapter before confirming the issue is in parent lookup or definition merging. State-level inheritance is a definition-building mechanism; if the parent XML is wrong, changing the repository will not fix it.

## 14. Design Principles for State-Level Inheritance

**Share a state with a clear responsibility.** A parent state should hold stable configuration genuinely shared by multiple flows, such as form binding, data-preparation hooks, and the Cancel event.

**Keep the child flow in charge of business specifics.** Model variables, target states, end-states, inputs/outputs, and specialized services still belong in the child flow unless you intentionally choose flow-level inheritance.

**Only one parent state per child state.** If you need to combine multiple configurations, consider creating a consolidated template state, using flow-level inheritance, or moving shared parts into services/view fragments.

**Do not treat merge as override.** Overlapping transition events or keyed elements can merge. Avoid unnecessary conflicts and test the final outcome.

**Use stable resource paths.** Parents located in separate folders should avoid relative view/resource paths that shift context during merging.

**Separate state inheritance from runtime composition.** When you need a real child flow to run with its own inputs/outputs and outcome, use `subflow-state`.

### Self-Practice Questions

1. Into which two identifiers is `shared-address#addressForm` parsed?
2. Why does `parent` on a `view-state` differ from `parent` on a root `flow`?
3. Must the flow containing the parent state be registered?
4. Why must child state and parent state share the same type?
5. Can one child state inherit from two parent states simultaneously?
6. If a parent state has `cancel → cancelled`, why must the child flow still declare `end-state` `cancelled`?
7. Is `<var>` in a parent flow automatically copied to the child when only one state is inherited?
8. Which state ID is active while execution is in the child: the parent ID or the child ID?
9. When both parent and child declare `transition on="cancel"`, should you assume the child overrides the parent?
10. Why can a relative view path in a parent point to the wrong place after merging?
11. Which method supplies parent resources in XML flow tests?
12. When should you choose a subflow instead of state-level inheritance?

## References

- [Spring Web Flow 3.0.2 Reference Guide — Flow Inheritance, Section 17.3 State-level Inheritance](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_state_level_inheritance)
- [Spring Web Flow 3.0.2 Reference Guide — Inheritance Algorithm](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_inheritance_algorithm)
- [Spring Web Flow 3.0.2 Reference Guide — Flow Registry](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_flow_registry_options)
- [Spring Web Flow 3.0.2 Reference Guide — Testing Flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_testing_flows)
- [Spring Web Flow 3.0.2 Reference Guide — Registering Flow Dependencies for Tests](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_registering_flow_dependencies)
- [Spring Web Flow 3.0.2 Reference Guide](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/)

These examples use Spring Web Flow 3.0.x XML syntax. When applying them in a project, cross-check your exact version, actual registry IDs, XML schemas, view resolvers, and test resource paths; state inheritance only merges the definition configuration of a single state and does not automatically provide shared models or persistence across flows.
