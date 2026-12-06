# Same-Type Constraint When Inheriting States in Spring Web Flow

An ordering system may have multiple flows: creating an order, editing an order, approving an order, and reviewing a saved order. These flows often share a review screen, a Back transition, an audit action, and some entry processing. If the entire screen configuration is copied across each flow, changing a shared rule forces developers to edit many places and easily introduces inconsistent behavior.

Spring Web Flow's **state-level inheritance** lets a state in a child flow inherit configuration from a state in a parent flow. However, this mechanism enforces an important constraint: **parent state and child state must be of the same type**. A `view-state` can only inherit from another `view-state`; it cannot inherit from an `action-state`, `decision-state`, or `end-state`.

This lesson belongs to the **Definition Inheritance** chapter of the `SPRING_WEB_FLOW` module. We will clarify the syntax for referencing a parent state, why both states must match in type, how Spring Web Flow merges contents, how state-level inheritance differs from flow-level inheritance, and how to test both valid and mismatched-type cases.

After this lesson, you will be able to:

- Explain state-level inheritance and its goal of reusing state configuration.
- Write the `parent="flowId#stateId"` attribute with valid syntax.
- Identify valid same-type and invalid mismatched-type state pairs.
- Explain why a `view-state` cannot inherit from an `end-state` or `action-state`.
- Distinguish state-level inheritance from whole-flow inheritance.
- Describe how transitions, actions, inputs, outputs, and other elements are merged.
- Register a parent flow in `FlowRegistry` and use abstract flows as shared definitions.
- Test configuration errors, view paths, transitions, and post-inheritance outcomes.

## 1. What Problem Does State-Level Inheritance Solve?

In Spring Web Flow, a flow definition consists of states and transitions. Each state defines a specific step in the journey, such as:

- `view-state`: renders a view and waits for a user event.
- `action-state`: executes an action and routes based on its outcome.
- `decision-state`: evaluates conditions to select a branch.
- `subflow-state`: invokes a subflow and waits for its outcome.
- `end-state`: terminates the flow with an outcome.

These states have distinct roles and lifecycles. When reusing a state's configuration, you must preserve the semantics of that state type.

For instance, three flows—`createOrder`, `editOrder`, and `approveOrder`—all have a review screen. All three may need:

- The same view displaying summary information.
- The same entry action to load default data.
- The same `back` transition returning to the details step.
- Certain transitions or actions specific to each flow.

You can define a base state in a shared flow and have each child flow inherit from that base state. That way, each flow keeps its own state ID in the final result while reusing the parent state's content.

```mermaid
flowchart TD
    P["Shared flow: common-review"] --> S["view-state: reviewBase"]
    S --> A["Shared view + on-entry + back transition"]
    A --> C1["Flow createOrder: view-state review"]
    A --> C2["Flow editOrder: view-state review"]
    A --> C3["Flow approveOrder: view-state review"]
    C1 --> M["Each child state merges parent config with its own config"]
    C2 --> M
    C3 --> M
```

**The same-type constraint guarantees that the merged state retains the same execution semantics.** A `view-state` must still be able to render a view and accept events; an `action-state` must still run actions; an `end-state` must still end the flow.

## 2. Syntax for Referencing a Parent State

State-level inheritance uses the `parent` attribute directly on the state element:

```xml
<view-state id="child-state"
            parent="parent-flow#parent-view-state" />
```

The `parent` value has two parts:

| Part | Meaning | Example |
| --- | --- | --- |
| `parent-flow` | Flow ID of the parent flow in the registry | `common-review` |
| `parent-view-state` | State ID inside the parent flow | `reviewBase` |
| `#` character | Separates flow ID and state ID | `common-review#reviewBase` |

Example:

```xml
<view-state id="review"
            parent="common-review#reviewBase" />
```

This means the `review` state of the current flow inherits from the `reviewBase` state in the flow whose ID is `common-review`.

Notes:

- The parent flow must be registered in `FlowRegistry` so Web Flow can find it.
- The reference uses the **flow ID in the registry**, not necessarily the XML filename.
- The parent state must exist inside the referenced flow.
- A child state may specify **only one parent state**.
- Parent state and child state must be of the same type.

### Where Does the Flow ID Come From?

When registering flows, the application can specify IDs explicitly:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
            id="common-review"
            path="/WEB-INF/flows/shared/common-review.xml" />
    <webflow:flow-location
            id="create-order"
            path="/WEB-INF/flows/orders/create-order.xml" />
</webflow:flow-registry>
```

With this setup, the child state references `common-review#reviewBase`. If no explicit ID is given, `FlowRegistry` follows rules to derive an ID from the flow's location; in that case, use the exact ID generated by the registry.

**Do not confuse the two `parent` attributes:**

- `<flow parent="...">` declares inheritance at the **entire flow level**.
- `<view-state parent="flowId#stateId">` or the corresponding state element declares inheritance at the **single state level**.

## 3. The Same-Type Constraint Is Mandatory

The Spring Web Flow documentation mandates that parent and child states must have the **same element type**. The example cited directly is that a `view-state` cannot inherit from an `end-state`; it can only inherit from another `view-state`.

### Valid Same-Type Pairs

| Child State | Parent State | Result Under Type Constraint |
| --- | --- | --- |
| `view-state` | `view-state` | Valid |
| `action-state` | `action-state` | Valid |
| `decision-state` | `decision-state` | Valid |
| `subflow-state` | `subflow-state` | Valid |
| `end-state` | `end-state` | Valid |

### Invalid Mismatched-Type Pairs

| Child State | Parent State | Why Invalid |
| --- | --- | --- |
| `view-state` | `end-state` | A `view-state` renders a view; an `end-state` ends the flow |
| `view-state` | `action-state` | A `view-state` waits for events; an `action-state` runs actions |
| `action-state` | `decision-state` | An `action-state` executes actions; a `decision-state` chooses branches |
| `subflow-state` | `view-state` | A `subflow-state` coordinates a child flow; a `view-state` displays a view |
| `end-state` | `view-state` | An `end-state` lacks the render-and-wait-for-event lifecycle of a `view-state` |

This constraint is a structural rule of flow definitions. Having the same name, transitions, or certain XML attributes **does not make two states the same type**.

### Invalid Example: view-state Inheriting from end-state

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <view-state id="review"
                parent="common-review#completed" />
</flow>
```

Suppose `common-review#completed` is an `end-state`. The definition above is invalid because the child state is a `view-state` while the parent state is an `end-state`.

### Invalid Example: action-state Inheriting from view-state

```xml
<flow xmlns="http://www.springframework.org/schema/webflow">
    <action-state id="loadSummary"
                  parent="common-review#reviewBase" />
</flow>
```

If `reviewBase` is a `view-state`, `loadSummary` cannot inherit from it. Renaming IDs will not fix the error; you must choose a parent state of the same type or redesign the shared piece.

**Proper approach:** if the goal is to reuse a data-loading action, create a parent `action-state` and let the child `action-state` inherit from it. If you want to reuse a view and transitions, use a parent `view-state`.

## 4. Valid Example: Multiple view-states Inheriting a Base view-state

Suppose order flows all need a review screen. A shared flow supplies the view, initialization action, and back transition. Each specific flow adds its own confirmation transition.

### 4.1. Parent Flow Containing the Base State

File `common-review.xml` registered with flow ID `common-review`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      abstract="true">

    <view-state id="reviewBase"
                view="/WEB-INF/views/shared/order-review">
        <on-entry>
            <evaluate expression="reviewPolicy.prepareCommonData()"
                      result="viewScope.commonData" />
        </on-entry>

        <transition on="back" to="details" />
    </view-state>

    <view-state id="details" view="/WEB-INF/views/shared/order-details">
        <transition on="next" to="reviewBase" />
    </view-state>
</flow>
```

The parent flow is marked `abstract="true"` because it only supplies shared configuration and is not designed for users to launch directly. An abstract flow cannot be executed like a normal flow; attempting to run it causes Web Flow to throw `FlowBuilderException`.

The `reviewBase` state has:

- State type: `view-state`.
- Shared view: `/WEB-INF/views/shared/order-review`.
- An `on-entry` action to prepare shared data.
- A `back` transition returning to the `details` state.

The view path is written **as an absolute path**. When a state from a parent flow is merged into a child flow, relative paths to parent resources may be resolved relative to the child flow's directory and fail.

### 4.2. Child Flow Inheriting the Base State

File `create-order.xml`:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <input name="orderId" type="long" required="true" />

    <view-state id="details" view="/WEB-INF/views/orders/details">
        <transition on="next" to="review" />
    </view-state>

    <view-state id="review"
                parent="common-review#reviewBase">
        <on-entry>
            <evaluate expression="orderService.loadSummary(orderId)"
                      result="viewScope.orderSummary" />
        </on-entry>

        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

Here:

- `review` is the **child state**, of type `view-state`.
- `common-review#reviewBase` is the **parent state**, also of type `view-state`.
- The child state inherits the shared view and `back` transition from the parent.
- The child state adds its own `on-entry` action to load the order summary.
- The child state adds a `confirm` transition to complete the flow.

The post-merge result is a `review` view-state belonging to `create-order`. It uses the child state's ID while receiving inherited content from `reviewBase`.

In the example, the parent state's `back` transition points to `details`. Since `details` exists in the child flow, the transition target resolves within the inherited flow. The beans `reviewPolicy` and `orderService` are application services that must be configured in the Spring context.

### 4.3. A Second Flow Reusing the Same Parent State

The `edit-order` flow can also declare:

```xml
<view-state id="review"
            parent="common-review#reviewBase">
    <on-entry>
        <evaluate expression="orderService.loadEditableSummary(orderId)"
                  result="viewScope.orderSummary" />
    </on-entry>

    <transition on="save" to="saved" />
</view-state>
```

The `edit-order` flow reuses the base state while keeping its own `save` transition. Since the parent state has `back` and the child state has `save`, both transitions can coexist in the merged state because their event keys differ.

## 5. Same Type Does Not Mean Verbatim Copy

State-level inheritance performs a **merge**, not a naive XML text copy. When a child state inherits from a parent state:

- Mergeable elements are combined according to each element type's rules.
- Elements present only in the parent are added to the result.
- Elements present only in the child are retained in the result.
- Same-type elements with matching keys have their child contents merged.
- Certain non-mergeable elements are preserved as independent elements.

Therefore, having the same type is the **prerequisite to initiate state inheritance**, whereas the actual outcome depends on the merge algorithm.

### Merge Keys of Common Elements

| Element | Merge Key or Rule |
| --- | --- |
| `view-state` | `id` |
| `action-state` | `id` |
| `decision-state` | `id` |
| `end-state` | `id` |
| `subflow-state` | `id` |
| `transition` | `on` and `on-exception` |
| `input` | `name` |
| `output` | `name` |
| `secured` | `attributes` |
| `on-entry`, `on-exit`, `on-render` | Action contents are merged per the lifecycle element's rules |

For instance, if both parent and child declare `on="back"`, the transition contents merge per the algorithm. If the parent has `back` and the child has `confirm`, they are two distinct keyed transitions and both appear in the resulting state.

### Mergeable vs. Non-Mergeable

Some Web Flow elements are designed to merge when sharing the same type and key. Other elements are kept intact rather than blending contents with a similar element.

| Group | Examples | Implication |
| --- | --- | --- |
| Mergeable | `view-state`, `transition`, `on-entry`, `input`, `output` | Contents can be merged by key |
| Non-mergeable | `bean-import`, `evaluate`, `exception-handler`, `persistence-context`, `render`, `set`, `var` | Preserved as independent elements |

Action elements such as `evaluate`, `render`, and `set` are prepended in certain merge cases so parent actions run first and their results can be consumed by child actions. Consequently, post-merge action execution order must be verified rather than inferred solely from line order in the child XML file.

### Example of Action Ordering When Merging

Suppose both parent and child states have `on-entry`:

```xml
<!-- Parent state -->
<view-state id="reviewBase" view="/WEB-INF/views/shared/review">
    <on-entry>
        <evaluate expression="reviewPolicy.prepareDefaults()"
                  result="flowScope.defaults" />
    </on-entry>
</view-state>

<!-- Child state -->
<view-state id="review"
            parent="common-review#reviewBase">
    <on-entry>
        <evaluate expression="orderService.loadSummary(orderId)"
                  result="viewScope.summary" />
    </on-entry>
</view-state>
```

Parent and child can both contribute actions to the same lifecycle element. Parent actions are inserted earlier under Web Flow's action merge rule; the child's action can use data prepared by the parent. If this order matters to business logic, write a test to confirm it.

## 6. State Inheritance Is Not Whole-Flow Inheritance

Spring Web Flow supports two forms:

| Criterion | Flow-Level Inheritance | State-Level Inheritance |
| --- | --- | --- |
| Declaration location | `parent` attribute on `<flow>` | `parent` attribute on a state |
| Scope | Entire flow definition | One specific state |
| Number of parents | Multiple parent flows allowed | Only one parent state |
| Syntax | `parent="common-transitions, common-states"` | `parent="common-review#reviewBase"` |
| Purpose | Share states, global transitions, exception handlers, and flow-wide settings | Extend an existing state |
| Same-type rule | Not a state-level pairing constraint | Parent and child states must have the same type |

Flow-level inheritance example:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      parent="common-transitions, common-exceptions">
    <view-state id="details" view="/orders/details">
        <transition on="next" to="review" />
    </view-state>
</flow>
```

State-level inheritance example:

```xml
<view-state id="review"
            parent="common-review#reviewBase">
    <transition on="confirm" to="completed" />
</view-state>
```

Do not use flow-level inheritance just to extend one state if you do not want to pull in other parts of the parent flow. Conversely, if many flows need shared global transitions and exception handlers, flow-level inheritance is usually a better fit.

### State-Level Inheritance Allows Only One Parent

Flow-level inheritance can declare an ordered list of parents. State-level inheritance references **one flow and one parent state**. If you need to combine multiple shared parts:

- Create a composite parent state that itself inherits from an appropriate parent flow, if your flow design permits.
- Extract shared behavior into actions/services or use flow-level composition.
- Use a subflow if the shared part is an independent journey with inputs/outputs.

Do not put a list of multiple parent states in a state's `parent` attribute expecting Web Flow to merge multiple states automatically.

## 7. The Parent Flow Must Be Registered and May Be Marked Abstract

Web Flow must find the parent flow in `FlowRegistry`. Registering a parent flow works just like registering a normal flow:

```xml
<webflow:flow-registry id="flowRegistry"
                       base-path="/WEB-INF/flows">
    <webflow:flow-location
            id="common-review"
            path="/shared/common-review.xml" />

    <webflow:flow-location
            id="create-order"
            path="/orders/create-order.xml" />
</webflow:flow-registry>
```

If the parent flow contains only shared states and must not be run directly, you can declare:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      abstract="true">
    <!-- Base states for other flows to inherit -->
</flow>
```

An abstract flow still needs to be registered so it can be referenced, yet it cannot be launched directly as a runnable flow. Running an abstract flow throws `FlowBuilderException`.

### View and External Resource Paths

When a parent state is merged into a child flow, relative resource paths in the parent may be interpreted relative to the child flow's directory. The Web Flow documentation recommends using **absolute paths** for external resources referenced from a parent flow.

Preferred example:

```xml
<view-state id="reviewBase"
            view="/WEB-INF/views/shared/review" />
```

instead of a relative path like:

```xml
<view-state id="reviewBase"
            view="review" />
```

This is especially important when the parent flow and child flow live in different directories.

## 8. How to Choose the Right Parent State

Before adding a `parent` attribute, identify which behavior the child state needs to reuse.

| Child State Need | Parent State Type to Choose |
| --- | --- |
| Needs a shared view, binding, events, and view transitions | `view-state` |
| Needs to run a shared action with the same outcome mappings | `action-state` |
| Needs shared branching conditions | `decision-state` |
| Needs the same subflow call and input/output mappings | `subflow-state` |
| Needs a shared completion outcome | `end-state` |

Examples:

- If two flows both need a confirmation screen, create a base `view-state`.
- If two flows both need to call `invoiceService.calculate` and branch by outcome, create a base `action-state`.
- If two flows both branch on `isEligible`, create a base `decision-state`.
- If two flows both call the `addressVerification` subflow with similar input/output contracts, create a base `subflow-state`.

Do not choose a parent state merely because it has a similar-looking XML snippet. Compare **lifecycle semantics** and state types first, then examine mergeable elements.

## 9. Common Errors When Inheriting States

| Symptom | Cause | Fix |
| --- | --- | --- |
| Flow fails to build | Parent and child states have different types | Choose a parent state of the same type |
| Parent flow not found | Wrong flow ID or parent flow unregistered | Verify the ID in `FlowRegistry` |
| Parent state not found | Wrong state ID after `#` | Verify state IDs in the parent flow |
| Transition points to nonexistent state | Parent state targets a state missing from the merged flow | Define the target state in the child or adjust the transition |
| View fails to render | Parent's relative path resolved relative to child | Use an absolute view/resource path |
| Actions run in wrong order | Misunderstood action merge rules | Review the merge algorithm and write tests |
| Transitions duplicated or merged unexpectedly | Parent and child share a transition `on` key | Clarify whether merge is desired or use a distinct event |
| Expected child to replace parent | Treated inheritance like Java override | Design around Web Flow merge semantics |
| Wanted multiple parents at state level | Misused state-level inheritance | Switch to flow-level inheritance or composition |
| Abstract parent flow launched | Used parent flow as a standalone runnable flow | Create concrete flows to launch; keep abstract flows as inheritance sources |

### Design Guidelines to Prevent Errors

1. Name parent states to reflect their shared role, such as `reviewBase` or `approvalBase`.
2. Keep parent flows small and focused on what is genuinely shared.
3. Avoid coupling parent states to variables that exist in only one child flow.
4. Use clear input/flow scope and service contracts for shared data.
5. Use absolute view/resource paths in parents.
6. Test the merge result and actual navigation paths of every child flow.

## 10. Testing the Same-Type Constraint

Tests should cover both **positive cases** and **negative cases**.

| Test Case | Configuration | Expectation |
| --- | --- | --- |
| `view-state` inherits `view-state` | `review` → `common-review#reviewBase` | Flow builds cleanly |
| `action-state` inherits `action-state` | `load` → `common-actions#loadBase` | Flow builds cleanly |
| `decision-state` inherits `decision-state` | `route` → `common-decisions#routeBase` | Flow builds cleanly |
| `subflow-state` inherits `subflow-state` | `verify` → `common-subflows#verifyBase` | Flow builds cleanly |
| `end-state` inherits `end-state` | `completed` → `common-outcomes#completedBase` | Flow builds cleanly |
| `view-state` inherits `end-state` | `review` → `common#completedBase` | Definition rejected due to type mismatch |
| `action-state` inherits `view-state` | `load` → `common#reviewBase` | Definition rejected due to type mismatch |
| Unregistered parent flow | `parent="missing#reviewBase"` | Fails to resolve parent |
| Nonexistent parent state | `parent="common#missingState"` | Fails to resolve parent state |
| Two transitions, different events | Parent has `back`, child has `confirm` | Both appear in the merged state |
| Two transitions, same event | Both parent and child declare `on="back"` | Contents merge per transition rules |
| Parent has shared action | `on-entry` in both parent and child | Verify actual action execution order |
| Parent view uses relative path | Parent and child in different directories | Test catches view resolution failure; switch to absolute path |
| Abstract parent invoked directly | Launch abstract flow | Throws `FlowBuilderException` |

### Testing with FlowExecution Tests

Spring Web Flow provides test harnesses such as `AbstractXmlFlowExecutionTests` for XML flows. For inheritance, tests should:

1. Load the child flow and parent flows in the test registry.
2. Confirm the child flow builds cleanly when parent and child states share the same type.
3. Launch the child flow and verify the initial state.
4. Fire events to enter the inherited state.
5. Verify view/state ID, inherited transitions, and child-specific transitions.
6. Verify actions and scoped data in the expected order.
7. Create a mismatched-type definition and assert that building/parsing rejects it.

Method names and harness setup may vary across Web Flow versions. Do not rely on a brittle exact error message string if the framework does not guarantee it; verify the configuration error and that the cause is a state type mismatch.

## 11. Hands-on Exercise: Shared Order Review Screen

Create a parent flow `common-order-review` and two child flows `create-order` and `edit-order`.

1. In the parent flow, declare a `view-state` `reviewBase` with a shared view and a `back` transition.
2. Register the parent flow in `FlowRegistry` with ID `common-order-review`; mark `abstract="true"` if it should not be launched directly.
3. In `create-order`, declare a `view-state` `review` with `parent="common-order-review#reviewBase"`; add a `confirm` transition.
4. In `edit-order`, declare another `view-state` inheriting the same parent state; add a `save` transition.
5. Run both flows, confirming the shared view, `back` transition, and each flow's specific transition work properly.
6. Create an invalid test configuration: have a `view-state` inherit an `end-state`; confirm the flow fails to build.
7. Create an `action-state` inheriting a `view-state`; record the rejection reason.
8. Add `on-entry` in both parent and child, then check action ordering after merging.
9. Move the parent flow to another folder, change relative view paths to absolute paths, and retest.
10. Write flow tests covering both positive and negative cases.

**Self-assessment questions:**

- Why cannot a `view-state` inherit from an `end-state`?
- What components does the state-level `parent` attribute require?
- Why does state-level inheritance allow only one parent whereas flow-level inheritance allows multiple parents?
- How are two transitions with the same event in parent and child handled?
- Must the parent flow be registered in `FlowRegistry`?
- When should a parent flow be marked abstract?
- Why can relative view paths in a parent break after merging?
- If you only want to share an action without sharing a view, which state type should you inherit?

## 12. References

- [Spring Web Flow 3.0.2 Reference Guide — Flow Inheritance](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#flow-inheritance): Section 17, covering flow-level inheritance, state-level inheritance, abstract flows, and the merge algorithm.
- [Spring Web Flow 2.5.1 Reference Guide — Flow Inheritance](https://docs.spring.io/spring-webflow/docs/2.5.1.RELEASE/reference/htmlsingle/): Section 9, describing the same-type constraint and `flowId#stateId` syntax.
- [Spring Web Flow GitHub repository](https://github.com/spring-projects/spring-webflow): source code, tests, and changes to the flow model builder.

## Takeaways

State-level inheritance allows a state in a child flow to inherit and merge configuration from **one parent state**. The reference has the form `flowId#stateId`, and the parent flow must be registered in `FlowRegistry`. The mandatory rule is that **parent and child states must have the same type**: `view-state` with `view-state`, `action-state` with `action-state`, `decision-state` with `decision-state`, `subflow-state` with `subflow-state`, or `end-state` with `end-state`. Web Flow merges elements by their type and key; inheritance is not a simple override like Java inheritance. Choose the matching state type, understand merge semantics, use abstract flows for shared configuration, and test both valid and mismatched-type cases before deployment.
