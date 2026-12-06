# Flow-Level Inheritance Using the parent Attribute

## 1. The Problem: Multiple Flows Sharing Common Navigation Rules

In **Spring Web Flow (SWF)**, each flow models a multi-step web journey using `state`, `event`, `transition`, actions, and sometimes `subflow` elements. When an application has multiple journeys such as account registration, support request submission, and order checkout, several behaviors commonly repeat:

- Across many screens, the `cancel` event ends the journey.
- Multiple flows share an `end-state` or a common error screen.
- Certain exception-handling rules or metadata initialization apply across many flows.
- Groups of flows may share a basic set of states/transitions and then add their own steps.

If all of those declarations are copied into every XML file, changing a shared rule easily causes drift across flows. **Definition inheritance (flow inheritance)** groups the common parts into a **parent flow** and declares the inheritance relationship in **child flows** via the `parent` attribute:

```xml
<flow parent="common-navigation">
    <!-- States and behavior specific to this flow -->
</flow>
```

This is a mechanism for **reusing and merging flow configuration when building definitions**, not calling the parent flow at runtime like a subflow. The child flow is still launched by its own ID and transitions between states according to the merged definition.

> The scope of this lesson is **`parent` on the root `<flow>` element** (flow-level inheritance). Do not confuse it with `parent` on `<view-state>` (single-state inheritance), or `parent` on `<webflow:flow-registry>` (registry hierarchy).

## 2. Exact Syntax of the parent Attribute

A child flow can inherit from **one** or **multiple** parent flows:

```xml
<!-- Single parent flow -->
<flow parent="common-navigation">
    <!-- ... -->
</flow>

<!-- Multiple parent flows, processed in the listed order -->
<flow parent="common-navigation, common-error-handling">
    <!-- ... -->
</flow>
```

`parent` is a **comma-separated list of flow IDs in `FlowDefinitionRegistry`**. It is not a filesystem path, a Java class, or a Spring bean name.

Key implications to remember:

1. `parent="common-navigation"` requires the registry to find a flow with ID `common-navigation`.
2. `parent="a, b"` merges the child flow with `a` first, then uses that result to merge with `b`. **Declaration order matters** when definitions overlap.
3. Shared elements are brought into the child flow according to Web Flow's merge rules; elements with matching keys can be **merged**, not arbitrarily replaced.
4. A parent flow can declare `abstract="true"` if it is used solely as a shared configuration template.
5. The child flow can still define `start-state` explicitly, keeping its own path and journey outcomes.

Diagram:

```mermaid
flowchart TD
    A["common-navigation (abstract)"] --> M["Definition Merge"]
    B["common-error-handling (abstract)"] --> M
    C["registration (parent=a,b)"] --> M
    M --> D["registration now has shared states, transitions, handlers"]
    D --> E["FlowExecutor runs registration"]
```

The arrows here depict the **definition-building process**, not subflow calls while a user interacts with the app.

## 3. Complete Example: Sharing Cancel Behavior Across Flows

Suppose an application has a `registration` flow for account sign-up and a `support-request` flow for submitting support tickets. Both must support `cancel`, while each flow keeps its own views and events.

We create a parent flow `common-navigation` to define `global-transitions` and the exit state.

### 3.1. Parent Flow: `common-navigation.xml`

Example path `/WEB-INF/flows/common/common-navigation.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      abstract="true">

    <end-state id="cancelled" />

    <global-transitions>
        <transition on="cancel" to="cancelled" />
    </global-transitions>

</flow>
```

In this file:

- `abstract="true"` states that the parent flow is only for configuration reuse.
- `cancelled` is an `end-state` that child flows can reference.
- `global-transitions` creates a transition for the `cancel` event on states where the transition mechanism allows it to apply.
- The file does not need to define registration or support-request forms; that is the child flow's responsibility.

**Why use `global-transitions`?** Because cancelling usually applies throughout the journey, not just on a single screen. Child flows can add per-state transitions without copying `<transition on="cancel" ... />` everywhere.

### 3.2. Child Flow: `registration.xml`

Example `/WEB-INF/flows/registration/registration.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      parent="common-navigation"
      start-state="enterProfile">

    <view-state id="enterProfile">
        <transition on="next" to="reviewProfile" />
    </view-state>

    <view-state id="reviewProfile">
        <transition on="back" to="enterProfile" />
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />

</flow>
```

This document defines two screens `enterProfile` and `reviewProfile`, one outcome `completed`, and specifies the initial state explicitly via `start-state="enterProfile"`. We intentionally omit form binding/validation in this example to focus on inheritance.

When the registry builds the `registration` flow, configuration from `common-navigation` is merged in. The child flow can accept the `cancel` event from either the registration screen or the confirmation screen and move to `cancelled` without redeclaring the transition in every state.

### 3.3. Resulting Definition After Merging

We can visualize the **logical result** as follows (this is a conceptual summary diagram, not an XML file Web Flow is required to emit):

```text
FlowDefinition: registration
│
├─ start-state: enterProfile                     [from child]
├─ view-state: enterProfile                      [from child]
│    └─ event next → reviewProfile
├─ view-state: reviewProfile                     [from child]
│    ├─ event back → enterProfile
│    └─ event confirm → completed
├─ end-state: completed                          [from child]
├─ end-state: cancelled                          [inherited from parent]
└─ global transition: cancel → cancelled         [inherited from parent]
```

The journey can proceed as:

```mermaid
stateDiagram-v2
    [*] --> enterProfile
    enterProfile --> reviewProfile: next
    reviewProfile --> enterProfile: back
    reviewProfile --> completed: confirm
    enterProfile --> cancelled: cancel (global)
    reviewProfile --> cancelled: cancel (global)
    completed --> [*]
    cancelled --> [*]
```

**Key point:** `registration` executes as a single flow that already contains the shared configuration. Inheriting `common-navigation` does not spawn a separate `FlowSession` for the parent; a new `FlowSession` only appears when a flow actually calls a subflow via `subflow-state`.

## 4. The Parent Flow Must Be Registered in the Flow Registry

Simply creating `common-navigation.xml` and writing `parent="common-navigation"` in the child **does not guarantee** the engine can find the parent. The parent flow must be present in the registry, just like any other flow.

Example Spring XML configuration (in a config file declaring the `webflow` namespace):

```xml
<webflow:flow-registry id="flowRegistry">

    <webflow:flow-location
            path="/WEB-INF/flows/common/common-navigation.xml"
            id="common-navigation" />

    <webflow:flow-location
            path="/WEB-INF/flows/registration/registration.xml"
            id="registration" />

    <webflow:flow-location
            path="/WEB-INF/flows/support/support-request.xml"
            id="support-request" />

</webflow:flow-registry>
```

Thanks to `id="common-navigation"`, the parent definition is identified consistently regardless of relative file location. `flowRegistry` must be wired to `FlowExecutor` and the application's Spring MVC integration components as usual.

If no explicit ID is given, Spring Web Flow can infer the ID from the file's location or name according to `FlowRegistry` and `base-path` conventions. In large modules, **declaring explicit IDs for shared parents** reduces the risk that moving file paths breaks `parent` references.

A common mistake is writing:

```xml
<!-- Incorrect intent: parent is not a file path -->
<flow parent="/WEB-INF/flows/common/common-navigation.xml">
```

Unless the registry literally uses that exact string as an ID, Web Flow cannot find the parent. The proper form in the example is `parent="common-navigation"`.

## 5. abstract="true": Protecting Flows Meant Only as Common Templates

Many parents contain only global transitions, exception handlers, or shared states. They **do not form a complete user journey** and should not be launched as standalone flows.

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      abstract="true">

    <!-- Definition reused by child flows -->

</flow>
```

When someone attempts to launch an abstract flow directly, Web Flow rejects it with a flow-building error, such as `FlowBuilderException` as described in the documentation. Being `abstract` **does not exclude the flow from the registry**: the parent still needs to be recognized by the registry so children can inherit from it.

Do not confuse this with a Java abstract class. A parent flow does not participate in method dispatch or become a Java instance instantiated while the child flow runs; it supplies configuration elements for the merge process.

## 6. Inheriting from Multiple Parent Flows and Merge Order

Spring Web Flow allows **multiple parents** at the `<flow>` level:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      parent="common-navigation, common-error-handling"
      start-state="enterProfile">

    <!-- States specific to registration -->

</flow>
```

Suppose:

- `common-navigation` defines `cancel → cancelled`.
- `common-error-handling` provides `end-state id="failed"` and a global transition for an appropriate error event.
- `registration` defines states `enterProfile`, `reviewProfile`, `completed`.

The engine takes the child definition, merges it with the first parent, and then merges with the second parent. **The intermediate result is treated as the "child" for the next merge.** That is why you should not treat two parents like two independent Java interfaces and assume no conflicts exist.

For example, a second parent providing only an error-navigation rule:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          http://www.springframework.org/schema/webflow/spring-webflow.xsd"
      abstract="true">

    <end-state id="failed" />

    <global-transitions>
        <transition on="fatalError" to="failed" />
    </global-transitions>

</flow>
```

Because the two parents in this example use different events and different `end-state`s, their roles are clear. If both define `on="cancel"` pointing to different targets, you must inspect the **merge rules** rather than assuming "the parent listed later overrides the earlier parent." Overlaps must be resolved intentionally and tested against the built flow.

## 7. Merge Algorithm: Not Java-Style Override

This is the most error-prone part.

In Java, a subclass can `@Override` a parent class method. In Spring Web Flow, **inheritance is an XML structural merge governed by per-element rules**. When child and parent definitions contain elements of the same type with matching keys per the rules, they are typically **merged**; elements present only in the parent are added to the result.

### 7.1. Mergeable Elements

The following table summarizes important matching keys from the Spring Web Flow documentation:

| Element | Matching Key When Merging | Practical Meaning |
|---|---|---|
| `flow` | Always merged | Merges the child definition with the parent |
| `view-state` | `id` | Duplicate IDs combine the state's contents |
| `action-state`, `decision-state` | `id` | Duplicate IDs require checking post-merge state behavior |
| `subflow-state`, `end-state` | `id` | Duplicate IDs have structural impact, cannot simply be read as replace |
| `input`, `output` | `name` | Declarations with the same name are evaluated for merging |
| `attribute` | `name` | Metadata with the same name can combine per element rules |
| `transition` | `on` and `on-exception` | Transitions on the same condition are common conflict points |
| `if` | `test` | Conditional branches with identical expressions are evaluated for merging |
| `on-start`, `on-end` | Always merged | Parent/child actions both participate in the lifecycle |
| `on-entry`, `on-exit`, `on-render` | Always merged | Actions on parent/child states are combined |
| `secured` | `attributes` | Security rules must be reviewed after merging |

Therefore, if a parent has `<view-state id="review">` and the child also has `<view-state id="review">`, they are **not implicitly two independent view-states**, nor does the child **automatically replace the parent state verbatim**. The outcome must be understood through merge rules at the `view-state` level and for nested child elements.

### 7.2. Elements That Do Not Merge with Matching Elements

The **non-mergeable** group is kept as individual elements in the result rather than blending contents into one element by key:

- `bean-import`
- `evaluate`
- `exception-handler`
- `persistence-context`
- `render`
- `set`
- `var`

**Non-mergeable does not mean ignored.** For example, two separate `evaluate` actions in `on-start` can both appear in the action list after merging.

The documentation also specifies **insertion position** rules: most elements pulled from a parent are added after existing elements in the child; however, actions such as `evaluate`, `render`, and `set` are inserted **at the beginning**. This allows a parent's shared action to supply data for a child's action, but it also means **side-effect ordering is mandatory to review when adding a parent**.

### 7.3. Example of a Lifecycle Hook in the Parent

Parent:

```xml
<on-start>
    <evaluate expression="flowAuditService.markStart()" />
</on-start>
```

Child:

```xml
<on-start>
    <evaluate expression="registrationService.prepare()" />
</on-start>
```

Since `on-start` is mergeable, both actions participate in the resulting configuration. Under the parent action insertion rule, `markStart()` is placed before the child action in this case. If both operations have side effects, you must test their order and repeatability; do not use inheritance to sneak in unclear business transactions.

In particular, adding a shared `on-start` can cause every child flow to invoke an extra service. Keep parent actions simple, idempotent where appropriate, and free of dependencies on variables that exist in only one specific child flow.

### 7.4. Design Bugs Caused by Duplicate IDs/Keys

Suppose the parent has:

```xml
<view-state id="review">
    <transition on="cancel" to="cancelled" />
</view-state>
```

And the child has:

```xml
<view-state id="review">
    <transition on="cancel" to="reviewCancelled" />
</view-state>
```

This is a **conflict point that needs analysis**, because `view-state` matches on `id` and `transition` matches on `on`/`on-exception`. Do not document internally that `reviewCancelled` definitely "overrides" `cancelled`. Redesign instead: put the cancel rule in one stable shared place, use a different event name, or split parents by purpose.

If states share an ID but have different types (`view-state` vs. `end-state`), there is no basis to treat them as a compatible pair. Audit and fix IDs before running rather than relying on accidental load-time error behavior.

## 8. How Does This Differ from State-Level Inheritance?

There are two forms of inheritance in Web Flow XML:

```xml
<!-- Flow-level: merges the entire flow definition -->
<flow parent="common-navigation, common-error-handling">
    ...
</flow>

<!-- State-level: inherits a single specific state -->
<view-state id="enterContact"
            parent="common-forms#contactForm">
    ...
</view-state>
```

| Criterion | `<flow parent="...">` | `<view-state parent="...">` |
|---|---|---|
| Scope | Entire flow definition | Only one state |
| Value format | One or more **flow IDs**, separated by commas | One **flow ID#state ID** |
| Number of parents | Allows multiple parent flows | One parent state |
| Element types | Flow → flow | Same-type state → same-type state |
| Best suited for | Sharing states, transitions, handlers, hooks | Sharing the structure of one screen/state |

What they have in common is that elements are also evaluated under merge rules. However, **state-level inheritance has no comma-separated multi-parent syntax** and requires parent and child states to have the same type—for example, a `view-state` inheriting from a `view-state`.

This lesson focuses on flow-level inheritance. When you only want to share a multi-field form screen or a single state's transitions, consider state-level inheritance or a dedicated view component to avoid pulling too many shared states into child flows.

## 9. How Does This Differ from Parent Registries and Subflows?

The three features below all relate to a "parent flow" but solve different problems:

| Mechanism | Declaration | Purpose | Adds a Runtime Step? |
|---|---|---|---|
| **Flow definition inheritance** | `<flow parent="common">` | Merges definitions when building flows | Does not create a separate parent execution |
| **Registry hierarchy** | `<webflow:flow-registry parent="sharedFlowRegistry">` | Looks up flow IDs in a parent registry when missing from the current one | Affects only definition lookup |
| **Subflow invocation** | `<subflow-state id="payment" subflow="payment">` | Calls a sub-journey with its own inputs/outputs and outcomes | Creates a `FlowSession` for the subflow |

For example, a checkout flow can **both** inherit `common-navigation` to get the cancel event **and** invoke a `payment` subflow to execute the payment step. The two concepts are compatible and independent: inheritance reuses configuration, whereas subflows structure runtime journeys.

## 10. Notes When Parents Contain Resources and Security

### 10.1. View and Resource Paths

When two flows live in different directories, relative resource paths inside a parent may be resolved **relative to the child's directory after merging**. The Spring Web Flow documentation recommends using **absolute** paths for external resources referenced in a parent.

Example:

```xml
<!-- Prone to failure when parent and child are in different directories -->
<view-state id="commonError" view="errors/commonError" />

<!-- Clearer when using a shared JSP -->
<view-state id="commonError"
            view="/WEB-INF/views/common/commonError.jsp" />
```

For JSF, Thymeleaf, or custom view resolvers, choose a view ID syntax compatible with your resolver. **Not every framework/view technology accepts the same absolute path format identically**; verify the application's actual resolution behavior.

### 10.2. Security Does Not Work Automatically Just by Being Inherited

A parent can contain security metadata:

```xml
<secured attributes="ROLE_USER" />
```

However, for the `secured` element to be enforced when the flow runs, the application still needs Spring Security integration and `SecurityFlowExecutionListener` configured for Spring Web Flow. A parent XML containing `secured` **does not replace** authentication/authorization rules at controllers, services, and resources.

When both parent and child declare `secured`, you must inspect the merged result. Do not assume a child declaration removes or relaxes a parent rule like a Java override.

### 10.3. Inherited Exception Handlers Can Have Broad Impact

A parent may provide a shared `exception-handler` for a group of flows. Adding this parent can cause errors previously handled at another layer to be caught by the flow's listener/handler and redirected in a new way. Verify handler order, caught exceptions, and recovery paths.

Avoid a catch-all handler that swallows every exception and sends the user to a "success" screen; that hides error signals, breaks transaction logic, and complicates production troubleshooting.

## 11. Organizing Parents Readably as Modules Grow in Flow Count

You can split parents into small rule sets:

```text
/WEB-INF/flows/
  common/
    common-navigation.xml         # cancel, back-to-home, common end states
    common-error-handling.xml     # system errors, recovery
    common-security.xml           # shared security metadata
  registration/
    registration.xml               # account creation steps
  support/
    support-request.xml            # support ticket steps
  checkout/
    checkout.xml                   # checkout steps
```

Example child flows:

```xml
<!-- registration.xml -->
<flow parent="common-navigation, common-error-handling"
      start-state="enterProfile">
    ...
</flow>

<!-- support-request.xml -->
<flow parent="common-navigation, common-error-handling"
      start-state="enterRequest">
    ...
</flow>

<!-- checkout.xml -->
<flow parent="common-navigation, common-error-handling"
      start-state="reviewCart">
    ...
</flow>
```

These short snippets illustrate the **configuration idea**; in real XML files you must declare namespaces and schemas as shown in the complete examples above.

Do not create a giant `base-flow` containing all behaviors. The larger a parent gets, the more child flows any change impacts. It is better for each parent to have one clear responsibility and contract: which state/event IDs it provides, which actions/handlers run, and which variables it expects.

### When Should You Use Flow-Level Inheritance?

Use it when **multiple flows** share a stable set of configuration: global cancel, common error transitions, common end states, or shared lifecycle hooks. When logic is used only once, a direct declaration inside the flow is often clearer. If you need to execute a sub-journey with its own inputs/outputs, use `subflow-state`.

## 12. Testing After Adding or Modifying a Parent

A small change in a parent can affect many child flows. You need to test both the **merged structure** and **runtime behavior** of each affected flow.

### 12.1. Example Test Matrix

| Scenario | What to Verify |
|---|---|
| Registry loads parent and child | Both IDs `common-navigation` and `registration` resolve properly |
| Launching abstract parent | Rejected per abstract flow rules |
| Launching `registration` | Starts at `enterProfile`, not at a shared state |
| `next` then `confirm` | Reaches `reviewProfile`, ends at `completed` |
| `cancel` at `enterProfile` | Transitions to `cancelled` via global transition |
| `cancel` at `reviewProfile` | Also transitions to `cancelled` |
| Adding a second parent | Correct merge order, no conflicting transitions/states generated |
| Child and parent share a state ID | Merged content preserves expected behavior |
| `on-start` actions on both sides | Invocation order and side effects are correct |
| Shared resource in another directory | View/path still resolves properly |
| Inherited security or exception handler | Authorization and recovery apply as designed |

### 12.2. How to Troubleshoot Initialization Failures

If Web Flow fails to load a child flow, check in order:

1. Does `parent` contain the **exact flow ID** rather than a mistaken file path?
2. Is the parent ID registered in `flowRegistry`, including any related hierarchical registries?
3. Does the parent XML have the proper namespace/XSD and valid element structure?
4. Are `view-state`, `action-state`, or `end-state` IDs colliding unintentionally?
5. Do inherited transitions have `to` targets pointing to states that exist in the resulting definition?
6. Are resources such as view IDs, templates, or bean names resolving relative to the child context in a way that breaks them?
7. Does the inheritance chain contain circular dependencies or conflicts across multiple parents?
8. If the flow uses security and exception handlers, does processing order match expectations?

For Java tests, you can use `spring-webflow-test` utilities or configure `FlowExecutor` in integration tests. The goal is to fire real events and assert outcomes/states, not merely check that the XML contains `parent="..."`.

## 13. Common Mistakes and Fixes

**Mistake 1 — Confusing `parent` with a file path.** When a child flow cannot find its parent, match the `parent` value against the **registry ID**, not folder names.

**Mistake 2 — Forgetting to register the parent flow.** An XML file existing on disk does not mean it belongs to the registry. Add it to `flow-registry` using an appropriate location or location pattern.

**Mistake 3 — Forgetting `abstract="true"`.** A parent holding only shared configuration could otherwise be requested as a normal runnable flow. Mark parents abstract when they are not standalone journeys.

**Mistake 4 — Assuming child overrides parent.** Putting the same `transition on="cancel"` with a new target in the child does not guarantee override semantics. Adjust the design to avoid giving the same key different meanings.

**Mistake 5 — Parent and child share a state name with different meanings.** `view-state id="review"` in multiple places easily produces hard-to-control merges. Name shared states after genuinely identical semantics or split parents.

**Mistake 6 — Relative views inside a parent.** After merging, resources may be resolved in the child's directory context. Use explicit view IDs/paths aligned with your view resolver.

**Mistake 7 — Adding parent `on-start` triggers unintended actions.** Every child using that parent will receive the action. Check input variable contracts, side effects, and action order.

**Mistake 8 — Confusing registry hierarchy with flow inheritance.** `<webflow:flow-registry parent="...">` only governs looking up flow definitions; it does not inject transitions from every flow in the parent registry into child flows.

**Mistake 9 — Believing inherited security replaces business authorization.** `secured` metadata requires proper listeners/configuration, and business services must still enforce data-level permissions.

## 14. Hands-on Exercise

Create a module with three flow definitions:

1. `common-navigation` as an abstract parent defining `cancel → cancelled`.
2. `registration` with `enterProfile → reviewProfile → completed` and `parent="common-navigation"`.
3. `support-request` with `enterRequest → reviewRequest → sent`, also inheriting `common-navigation`.

Then:

- Register all three flows with explicit IDs.
- Trigger `cancel` in different view-states to verify the global transition.
- Add a parent `common-error-handling` with `fatalError → failed`, and have the children inherit both parents.
- Add `on-start` to the parent and a separate action in the child; observe call order.
- Intentionally define a different `transition on="cancel"` in the child, then inspect the merged configuration/behavior to see why override must not be assumed.
- Move the parent file to another directory and check view paths if the parent contains a shared view.

**Completion criteria:** both child flows follow their own paths, handle cancellation consistently, the parent cannot be launched directly, and no ID collisions or unintended side effects occur.

## 15. Takeaways for Project Application

- Use `parent` on `<flow>` to reuse **flow definitions**, not to invoke a parent flow at runtime.
- The `parent` value is a list of **flow IDs** from the registry; multiple IDs can be comma-separated and are merged **in order**.
- Parents acting solely as configuration bases should declare `abstract="true"` and still be registered.
- Inheritance performs a **merge**, with no Java-style `@Override`; duplicate state IDs or transition keys must be examined carefully.
- When a parent provides actions, exception handlers, security, or resources, test the impact across all affected child flows.
- Flow-level inheritance fits shared rules; subflows fit independent sub-journeys; state-level inheritance fits a single state.

### References

- [Spring Web Flow 2.5.1 Reference Guide — Chapter 9: Flow Inheritance](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/#_flow_inheritance) — inheritance types, `parent`, `abstract`, and the merge algorithm.
- [Spring Web Flow 2.5.1 Reference Guide — System Setup](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/#_system_setup) — registering flow definitions, assigning IDs, and FlowRegistry hierarchy.
- [Spring Web Flow 2.5.1 Reference Guide — Defining Flows](https://docs.spring.io/spring-webflow/docs/2.5.x/reference/html/defining-flows.html) — `view-state`, `end-state`, events, and transitions.
- [Spring Web Flow — Official test suite flow inheritance example](https://github.com/spring-projects/spring-webflow/blob/main/spring-webflow/src/test/java/org/springframework/webflow/engine/model/builder/xml/flow-inheritance-parent.xml) — illustrates `global-transitions` in a parent.
