# Configuration Reuse Objectives with Flow Inheritance in Spring Web Flow

## 1. The Problem: Multiple Journeys, Much Duplicated Configuration

In **Spring Web Flow (SWF)**, a *flow* describes a web journey using `state`, `event`, and `transition` elements. A flow can combine `view-state` for form input, `subflow-state` for invoking child journeys, scopes for retaining data across requests, along with error handling and Spring MVC integration.

Suppose a system has three journeys:

- **Consultation booking:** enter details → review → confirm.
- **Course registration:** enter details → choose course → confirm.
- **Quote request:** enter request → review → submit.

Each journey's specific content differs, yet all of them share the need to handle a **Cancel** button, an end page when the user cancels, and certain error-handling rules. If the entire XML configuration is copied across flows, a small change to a shared rule must be applied in multiple places. It becomes easy for one flow to be updated while another continues running the old rule.

**Flow inheritance** lets you declare a portion of configuration in a *parent flow* and incorporate that portion into *child flows*. The goal is to reuse parts that genuinely share the same meaning across multiple journeys, while each child flow retains its own business steps and data.

This lesson belongs to the **Definition Inheritance** chapter; its focus is understanding **why flow inheritance is needed, what it reuses, how it is merged, and when not to use it**.

### After this lesson, you will be able to

1. Identify repeated configurations suitable for extraction into a parent flow.
2. Explain the differences between **definition inheritance**, **subflow invocation**, and Java class inheritance.
3. Write an abstract parent flow and a child flow inheriting at the flow level via the `parent` attribute.
4. Recognize cases for state-level inheritance, understanding the single-parent-state limit and same-state-type rule.
5. Analyze **merge** semantics, avoiding expecting object-oriented override behavior.
6. Register a parent flow, test inherited transitions, and control the impact when modifying shared rules.

## 2. Configuration Reuse Objectives

| Objective | Reusable Configuration | Value to the Project |
|---|---|---|
| **Reduce duplication** | `global-transitions` for events like `cancel`, `help`; shared end-states | Maintain in one place instead of editing numerous flow files. |
| **Standardize behavior** | Cancellation navigation, certain exception handlers, shared actions | Journeys react consistently to the same event or error. |
| **Share navigation skeletons** | Shared states or shared state configurations | New flows only need to declare differing steps. |
| **Separate responsibilities** | Parent holds technical rules; child describes the business journey | Child flow diagrams stay readable, reducing developer confusion. |
| **Support extensibility** | Parent flow is registered and reused by many flows | Adding new journeys is faster when following shared conventions. |
| **Reduce change risk** | Centralize verification of shared rules at the parent | Changes can be controlled with test suites across all children. |

However, inheritance does **not** mean every journey must share the same business logic. For example, booking and refund flows may both handle `cancel`, yet have different validation or data-rollback requirements. Only share parts that have **stable semantics** across all child flows.

In large projects, shared configuration typically revolves around navigation, error responses, and technical policies. Fee calculation, inventory checks, order persistence, or authorization should live in appropriate services; do not force two flows to inherit the same behavior merely because they have a state with the same name.

## 3. Distinguishing Inheritance, Subflows, and Java Inheritance

The term *inheritance* can lead learners to think of `extends` in Java. It is important to grasp the exact timing of reuse:

| Mechanism | When Does It Happen? | What Purpose Does It Serve? | Key Characteristics |
|---|---|---|---|
| **Flow inheritance** | When the flow definition is built from XML | Merges parent configuration into the child | Corresponding elements are **merged**; the child does not override parent elements like a Java class. |
| **Subflow** | When the flow **runs** and reaches a `subflow-state` | Executes a sub-journey with its own inputs, outcomes, and lifecycle | The parent flow pauses, the subflow runs, and then returns an outcome. |
| **Java inheritance** | At the Java class structure level | Reuses class properties/methods and polymorphism | Methods can be overridden according to Java rules. |
| **Spring bean reuse** | When configuring and invoking beans/services | Shares business or infrastructure processing | One service can be called from multiple flows without needing inheritance. |

**Key point:** flow inheritance does not automatically create a child flow invocation at runtime. After the build step, a flow definition already contains the inherited configuration. If a process such as authentication or address selection needs to be **executed separately** and return a result to the calling flow, `subflow-state` is usually more appropriate.

```mermaid
flowchart TB
    P["Parent definition: common-navigation"] -->|merged at build time| C1["Child flow: book-meeting"]
    P -->|merged at build time| C2["Child flow: course-registration"]
    P -->|merged at build time| C3["Child flow: request-quote"]
    C1 -->|runtime: reaches subflow-state if present| S["Independent flow: choose-address"]
    S -->|returns outcome| C1
```

Three child flows can inherit the same cancellation rule while each flow retains its own model, validators, services, and step sequence.

## 4. Flow-Level Inheritance: Inheriting Configuration for the Entire Flow

### 4.1. Defining a Shared Parent

Suppose every journey must accept a `cancel` event from a `view-state` and end with the `cancelled` outcome. Create an illustrative file `/WEB-INF/flows/common-navigation/common-navigation.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      abstract="true">

    <global-transitions>
        <!-- Cancelling does not require binding/validating the current form data. -->
        <transition on="cancel" to="cancelled" bind="false" />
    </global-transitions>

    <end-state id="cancelled" />
</flow>
```

Meaning:

- `abstract="true"` marks the definition as a base for inheritance, not intended for users to launch directly.
- `<global-transitions>` defines events applied across the flow's views.
- `<transition on="cancel" to="cancelled" bind="false" />` defines navigation on cancellation; `bind="false"` ensures the cancel action does not depend on data the user just entered.
- `<end-state id="cancelled" />` provides the target state for the shared transition.

When a request attempts to launch an abstract flow directly, Spring Web Flow reports a flow-building error (`FlowBuilderException`), because it is a blueprint meant for inheritance. **Abstract does not mean registration is unnecessary:** the parent flow must still be resolvable via `flow-registry`.

This is an example of one common rule. For applications with special requirements—such as cancelling a transaction that has already persisted data—you should not transition straight to `cancelled` by default, but instead check rollback procedures, cancel confirmation, or service-level cleanup.

### 4.2. Child Flow Declaring `parent`

Create `/WEB-INF/flows/book-meeting/book-meeting.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      parent="common-navigation"
      start-state="enterDetails">

    <!-- This is the dedicated model for the meeting booking journey. -->
    <var name="meetingForm"
         class="com.example.meeting.MeetingForm" />

    <view-state id="enterDetails" model="meetingForm">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review">
        <transition on="back" to="enterDetails" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

`MeetingForm` is an illustrative Java bean assumed to be defined in the application; form rendering and data validation also need appropriate integration. In the example, the child XML itself does **not** redeclare the `cancel` event or the `cancelled` end-state.

After merging:

- The `book-meeting` flow has its own states `enterDetails`, `review`, and `completed`.
- The flow receives `global-transitions` for the `cancel` event and gets the `cancelled` end-state from the parent.
- On both the entry screen and the review screen, the `cancel` button can end the flow according to the shared rule.
- The `next`, `back`, and `confirm` events remain `book-meeting`'s own workflow.
- `start-state="enterDetails"` makes the initial state explicit, without relying on readers inferring it from state ordering after merging.

Another flow can use the same parent:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      parent="common-navigation"
      start-state="chooseCourse">

    <view-state id="chooseCourse">
        <transition on="next" to="verifyRegistration" />
    </view-state>

    <view-state id="verifyRegistration">
        <transition on="submit" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

This is a second independent example for a course registration journey. It reuses the cancellation rule without using `MeetingForm` or the booking states.

### 4.3. Sketching the Inheritance Result

```mermaid
flowchart LR
    subgraph Parent["common-navigation (abstract)"]
        G["global: cancel → cancelled"]
        E["end-state: cancelled"]
    end
    subgraph Child["book-meeting (child)"]
        D["enterDetails"] -->|next| R["review"]
        R -->|back| D
        R -->|confirm| O["completed"]
    end
    G -. "merged" .-> D
    G -. "merged" .-> R
    D -. "cancel" .-> E
    R -. "cancel" .-> E
```

The diagram only illustrates the resulting configuration conceptually: `global-transitions` applies from views in the flow, rather than generating identical local XML transitions inside every `view-state`.

## 5. Mandatory Requirement: Registering the Parent in FlowRegistry

The name `parent="common-navigation"` is a **flow ID**, not a Java class name, and does not necessarily match a folder name. Web Flow must be able to resolve the flow ID through `flow-registry`.

Example Spring XML configuration, with paths following the hypothetical structure above:

```xml
<beans xmlns="http://www.springframework.org/schema/beans"
       xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
       xmlns:webflow="http://www.springframework.org/schema/webflow-config"
       xsi:schemaLocation="
           http://www.springframework.org/schema/beans
           https://www.springframework.org/schema/beans/spring-beans.xsd
           http://www.springframework.org/schema/webflow-config
           https://www.springframework.org/schema/webflow-config/spring-webflow-config.xsd">

    <webflow:flow-registry id="flowRegistry">
        <webflow:flow-location
            id="common-navigation"
            path="/WEB-INF/flows/common-navigation/common-navigation.xml" />

        <webflow:flow-location
            id="book-meeting"
            path="/WEB-INF/flows/book-meeting/book-meeting.xml" />
    </webflow:flow-registry>

    <webflow:flow-executor id="flowExecutor" />
</beans>
```

A real application also needs Spring MVC `FlowHandlerMapping`/`FlowHandlerAdapter` configuration, view resolvers, and business beans; the XML snippet above illustrates **definition registration to support inheritance**.

If using Java config, the equivalent idea is adding both resources to `FlowDefinitionRegistryBuilder` with consistent IDs. When flow IDs are automatically inferred from paths or `base-path`, you must check the actual ID. For instance, `parent="common-navigation"` will not resolve if the registry only knows the parent flow under the ID `shared/common-navigation`.

### Preflight When the Parent Is Not Found

1. Verify whether the parent flow file is registered in the registry used by the child flow.
2. Match the exact flow ID, including `base-path` and automatic ID assignment rules.
3. Check whether the parent XML is valid and whether it uses the same `FlowRegistry` or a registry hierarchy capable of resolving the ID.
4. Ensure `parent` does not form a cycle across a chain of other parents.
5. Try loading the flows in a test environment to catch configuration errors early.

The mere presence of an XML file in a project directory is **not enough** for a child flow to find its parent if the file is not registered under the required ID.

## 6. State-Level Inheritance: Sharing Configuration for a Single State

You do not always need to pull an entire parent configuration into a child. When multiple views share the same technical rules for **one step**, Web Flow supports `parent` directly on a state element.

### 6.1. Template State

Suppose we want several forms to share how the `cancel` event is handled. Create a parent flow with a template view-state:

```xml
<!-- common-form.xml -->
<flow xmlns="http://www.springframework.org/schema/webflow"
      abstract="true">

    <view-state id="formTemplate">
        <transition on="cancel" to="cancelled" bind="false" />
    </view-state>
</flow>
```

This parent flow must be registered under the ID `common-form`. The `formTemplate` state only carries shared configuration; it does not have a fixed model or view name for every form.

### 6.2. Only One State in the Child Inherits

```xml
<!-- request-quote.xml -->
<flow xmlns="http://www.springframework.org/schema/webflow"
      start-state="enterRequest">

    <var name="quoteForm" class="com.example.quote.QuoteForm" />

    <view-state id="enterRequest"
                parent="common-form#formTemplate"
                model="quoteForm">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review">
        <transition on="back" to="enterRequest" />
        <transition on="submit" to="completed" />
    </view-state>

    <!-- State-level inheritance does not automatically bring along other parent states. -->
    <end-state id="cancelled" />
    <end-state id="completed" />
</flow>
```

The expression `parent="common-form#formTemplate"` has two parts:

- `common-form` is the **ID of the parent flow** in the registry.
- `formTemplate` is the **ID of the state** inside that parent flow.

`enterRequest` receives the `cancel` transition from `formTemplate` and adds its own `next` transition. The `review` state does not use `parent`, so it does not automatically receive the `cancel` transition from `formTemplate`. This is an important difference from `global-transitions` in flow-level inheritance.

**Limitations:** state-level inheritance can specify only **one parent state**; the parent state and child state must be of the **same type**. For example, a `view-state` can only inherit from another `view-state`, not from an `end-state`. If `parent="..."` refers to an unregistered flow/state or a mismatched type, flow building fails.

### 6.3. Choosing the Inheritance Level by Need

| Need | Suitable Level | Reason |
|---|---|---|
| Every screen in a flow shares a cancel button | Flow-level inheritance | Applies global transitions across the entire flow. |
| Only one form screen uses a special transition | State-level inheritance | Scopes the change to the state that opts into inheritance. |
| Multiple flows share an independent business segment | `subflow-state` | Reuses by invoking a flow at runtime. |
| Multiple flows need the same calculation/validator | Spring bean or service | Shares processing without extending navigation XML. |

Do not overuse state-level inheritance just to reuse a single simple line of XML. The cognitive cost of tracing parent-child relationships can outweigh the benefit if the rule is not genuinely shared across multiple states.

## 7. Why Is This Merge, Not Override?

A crucial property of Spring Web Flow is that **a child does not replace an entire element defined in the parent the way method overriding works in Java**. When building the child definition, the engine applies merge rules based on element type.

Suppose both parent and child declare `<view-state id="review">`: these are not two differently named screens, nor does the child simply erase the parent. SWF inspects the corresponding configurations to merge them. Therefore, if the parent's `review` contains a transition or action, you must account for the child still receiving that configuration.

### 7.1. Conceptual Rules

1. A **mergeable** element in the parent with the same type and key attribute as one in the child will have its contents merged.
2. If there is no matching element, the element from the parent is added to the child definition.
3. A **non-mergeable** element is added to the result intact, rather than being merged into an element of the same type.
4. Element ordering after merging follows Web Flow XML rules. Most additional elements from the parent appear after the child's elements; however, certain actions such as `evaluate`, `render`, and `set` are prepended so values produced by parent actions can be used by child actions.

The following table summarizes several rules from the official documentation:

| Element | Mergeable? | Key for Determining Correspondence |
|---|---|---|
| `view-state` | Yes | `id` |
| `action-state` | Yes | `id` |
| `decision-state` | Yes | `id` |
| `subflow-state` | Yes | `id` |
| `end-state` | Yes | `id` |
| `transition` | Yes | `on` and `on-exception` |
| `attribute` | Yes | `name` |
| `input`, `output` | Yes | `name` |
| `on-start`, `on-entry`, `on-exit`, `on-render`, `on-end` | Yes | Merged by corresponding element type |
| `var` | No | Added to the result intact |
| `exception-handler` | No | Added to the result intact |
| `evaluate`, `set`, `render` | No | Added to the result intact |
| `bean-import`, `persistence-context` | No | Added to the result intact |

When the same transition or state appears in both parent and child, **do not assume intuitively that the child configuration overwrites the parent**. Check the corresponding merge rules and test the resulting flow, especially if the same event has different actions or conditions.

### 7.2. Situations That Easily Cause Surprises

Parent:

```xml
<view-state id="review">
    <transition on="cancel" to="cancelled" />
</view-state>
```

Child:

```xml
<view-state id="review">
    <transition on="back" to="enterDetails" />
</view-state>
```

When the `review` state shares the same `id`, transitions for different events can coexist after merging. You must not conclude that the child only has `back` because the child XML does not mention `cancel`.

Another risk: the parent has an `<evaluate>` action in `on-entry`; the child also adds its own action and expects it to run first. Merge ordering can cause the parent action to run first; if there are side effects or data dependencies, runtime behavior changes. Therefore, share actions that have minimal context coupling, clear outcomes, and test coverage.

### 7.3. Multiple Parents at the Flow Level

Spring Web Flow supports **multiple inheritance** at the flow level:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      parent="common-navigation, common-auditing"
      start-state="enterDetails">

    <view-state id="enterDetails">
        <transition on="next" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

This is an illustrative snippet; both parents must actually be present in the registry and have compatible configurations. SWF processes the list **in order**: it merges with the first parent, then uses that result as the child for merging with the second parent. Ordering cannot be treated as meaningless.

Each parent should have **one clear responsibility** to reduce naming conflicts among states, events, variables, and actions. When multiple parents configure the same state or event, you must understand the merge order and verify the result in tests.

## 8. Design Decisions That Keep Inheritance Useful Long-Term

### 8.1. Separating "Shared" and "Specific" by Semantics

Commonly helpful choices:

- **Shared:** standardized `cancel` navigation; handling a group of technical exceptions; states for uniform help screens; actions preparing common display data.
- **Specific:** DTO definitions, business confirmation logic, payment conditions, step counts, situational access permissions, save/rollback actions.
- **Needs evaluation:** validation and security policies. These can be shared if equivalent semantics are guaranteed; if child flows have different permissions or business conditions, unconditional inheritance may be inappropriate.

For form binding, the parent should not dictate whether a model belongs to `viewScope` or `flowScope` for all child flows. Let the child own its model and related business transitions, unless the data genuinely shares a uniform structure and lifecycle.

### 8.2. Prefer Abstract, Stable Parents

Parents used solely to bundle configuration should declare `abstract="true"`. This clarifies intent, avoids exposing an endpoint for an incomplete journey, and catches misconfiguration. Still, a parent remains a definition that must be maintained and registered.

A parent containing only shared rules is usually easier to manage than a full parent packed with a complex business flow's logic. Do not build multi-level inheritance hierarchies if the team cannot quickly tell "where this event comes from."

### 8.3. Watch Out for Relative Resource Paths

An easily overlooked detail: **paths to external resources declared in a parent can be resolved relative to the child's directory after merging**. For example, a parent in `/WEB-INF/flows/shared/` references `views/error`, while the child is in `/WEB-INF/flows/booking/`; after merging, the relative path may point elsewhere.

Per the official documentation, external resources in a parent should use **absolute paths or paths suited to the resolver mechanism** instead of relying on the parent's directory. Verify how `view` names, imports, message bundles, and other resources referenced by the parent actually resolve.

### 8.4. Treat the Parent as a Contract

One rule in a parent can serve many child flows. Before changing a parent, determine:

1. Which children inherit from the parent?
2. Which shared events/states are affected?
3. Do any children define the same `id`, `on`, or `on-exception` keys that trigger merging?
4. Do any actions alter execution order or mutate data?
5. Do each child's test cases verify the expected behavior?

Use consistent flow ID naming and document the parent's purpose right alongside the shared configuration so maintainers understand cascading effects.

## 9. Testing the Reuse Mechanism and Common Pitfalls

Flow inheritance is typically processed during definition building, so you should test both **configuration loading** and **event/runtime behavior**.

| Scenario | How to Test | Expectation |
|---|---|---|
| Registered parent | Initialize `FlowRegistry` with parent and child | Child builds successfully. |
| Missing parent in registry | Intentionally use a nonexistent ID in a test environment | Fails with a configuration error rather than silently ignoring inheritance. |
| Cancel from entry screen | Start `book-meeting`, send `cancel` event | Reaches `cancelled` end-state even though child defines no local transition. |
| Cancel with invalid form input | Submit invalid data alongside `cancel` event | `bind="false"` allows cancellation under the shared policy. |
| Specific business flow | Send valid `next` then `confirm` | Still progresses through `enterDetails → review → completed`. |
| State-level inheritance | Send `cancel` at `enterRequest` | Inheriting state accepts the transition; other states do not automatically receive it. |
| Merging same `id` | Both parent and child declare `review` | Verify transitions/actions from both sides persist and ordering is appropriate. |
| Multiple inheritance | Swap the order of two IDs in `parent` in a dedicated test | Compare definitions or behavior to uncover order dependencies. |
| Parent resources | Render views/actions using external resources | Paths still resolve properly from the child's context. |
| Abstract flow | Attempt to launch the abstract flow directly | Rejected according to the `abstract` mechanism. |

A good test suite should have at least one case for **each child flow affected by a parent**. Testing the parent alone cannot guarantee that every child's merged configuration is accurate.

In a Spring MVC environment, web tests can start the flow through the handler, send events via requests, and inspect the resulting state/response. At the Web Flow level, use the version-appropriate test support to trigger events/states and assert outcomes. Do not copy inheritance configuration into tests; tests should load the actual flow XMLs to catch ID, XML schema, and merge errors.

### Diagnostic Scenarios

**"Child flow cannot find parent."** Check the registry and declared ID, then verify the location path. Do not assume `parent` is a file path.

**"Child cannot remove a transition from parent."** This is a consequence of merging. If two business processes do not share that behavior, redesign the parent boundary or create a specialized parent rather than expecting Java-style overriding.

**"An action unexpectedly runs twice or in the wrong order."** Check whether both parent and child have the same `on-entry`/`on-start` block or the same event; verify merge rules and action ordering.

**"A form screen loses data when changing state."** Inheritance does not replace scope management. For wizards, models usually need `flowScope` if shared across multiple steps; `viewScope` lives only while in the corresponding view-state.

**"The flow runs, but an inherited page does not render properly."** Check the `view` and resources referenced by the parent, especially relative paths after merging.

**"Adding a new parent changed validation/security."** Inspect configurations added at the flow/state level, actions, and conditional policies. Re-run behavior and access-control test suites across all affected flows.

## 10. Hands-on Exercise: Extracting Cancellation Configuration to a Parent

An application has two flows, `register-member` and `book-consultation`. Each currently declares on its own:

```xml
<global-transitions>
    <transition on="cancel" to="cancelled" bind="false" />
</global-transitions>
<end-state id="cancelled" />
```

Follow these steps:

1. Create a `common-navigation` definition with `abstract="true"` containing the shared cancellation configuration.
2. Register `common-navigation` in the flow registry with the exact ID.
3. Add `parent="common-navigation"` to both child flows; remove the duplicated declarations that are no longer needed.
4. Declare each child's own states, specify `start-state` explicitly, and finish successfully through its own end-state.
5. Test cancellation from at least two different views; also test cancelling when form data is invalid.
6. Add a `request-support` flow that only wants to handle `cancel` in **one** state, then weigh state-level inheritance against flow-level inheritance.
7. Describe the consequences when the parent adds a `help` event and when a child also defines a `help` transition with the same key.

### Self-Check Questions

- Can a parent flow be declared `abstract="true"` and still be inherited from?
- Why does `parent="common-navigation"` require a resolvable registry ID?
- When both parent and child declare `view-state id="review"`, what mechanism is applied?
- Why does state-level inheritance affect only one state and require `flowId#stateId`?
- In what situation should `subflow-state` be chosen instead of flow inheritance?
- Why must every child be retested after modifying a shared parent?

If you can answer the questions above and read the merge result of the example, you have grasped the architectural goal of flow inheritance: **centralizing genuinely shared configuration so each journey keeps its own logic while baseline behavior stays consistent**.

## 11. References

- [Spring Web Flow 3.0.x Reference Guide — Flow Inheritance](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#_flow_inheritance): flow-level and state-level mechanisms, abstract flows, merging, and the list of mergeable/non-mergeable elements.
- [Spring Web Flow 3.0.x Reference Guide — Global Transitions](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/): `<global-transitions>` syntax and events applied across views.
- [Spring Web Flow 3.0.x Reference Guide — FlowRegistry](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/): flow registration, flow ID assignment, `base-path`, and Spring MVC configuration.
