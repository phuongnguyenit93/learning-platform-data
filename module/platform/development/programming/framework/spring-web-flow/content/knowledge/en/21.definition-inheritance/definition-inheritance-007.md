# Element Merge Rules Instead of Java Override Assumptions

## 1. Why Understand the Merge Algorithm?

Spring Web Flow allows a flow or a state to inherit configuration from a parent definition. The goal is to reuse elements such as states, transitions, hooks, and metadata without copying an entire flow.

A common source of errors is reading the **parent** attribute and reasoning in terms of Java's inheritance model: when a subclass redeclares a method or field, the parent's version is overridden. **Spring Web Flow does not work that way.** When building an inherited definition, the engine merges parent and child configurations according to rules specific to each element in the Flow Definition Language.

There are two groups of elements:

- **Mergeable:** if parent and child elements have the same type and the same matching key, their contents are merged recursively. If there is no matching element in the child, the parent element is added to the result.
- **Non-mergeable:** the element is preserved as-is in the result; the algorithm does not merge parent and child contents into a single element.

Element ordering also follows rules. Parent elements added to the result normally appear after child elements, except actions such as **evaluate**, **render**, and **set**: actions from the parent are placed at the beginning so that results from parent actions can be used by child actions.

> **Proper mental model:** View inheritance as building a new definition from multiple configuration pieces. To know whether an element gets combined, added separately, or preserved intact, inspect its element type, merge key, and ordering rule.

This lesson belongs to the **Definition Inheritance** chapter of the **SPRING_WEB_FLOW** module. The module helps model multi-step journeys using states, events, transitions, and subflows while practicing form binding, validation, scopes, sessions, Spring MVC integration, testing, and error recovery. This lesson focuses on the merge algorithm so learners can design parent/child definitions with clear, testable results.

### Learning Objectives

After this lesson, you will be able to:

1. Explain why Web Flow inheritance is not Java-style override.
2. Describe the steps of the merge algorithm when building a child flow.
3. Distinguish mergeable and non-mergeable elements.
4. Look up the merge key for each element.
5. Understand recursive merging, handling of parent-only elements, and action ordering.
6. Avoid conflicts when both parent and child declare transitions, variables, or exception handlers.
7. Understand ordering when a flow inherits from multiple parents and the limits of state-level inheritance.
8. Test the post-merge definition rather than checking individual XML files in isolation.

## 2. Mental Model: The Outcome Is One Merged Definition

Suppose a parent flow provides a shared review state. The child flow wants to add a `confirm` event and a data-preparation action. Web Flow does not run the parent state and then call the child state. It creates **one state in the child definition** whose contents are merged from both sides.

```mermaid
flowchart TD
    P["Parent definition"] --> A["Read parent elements"]
    C["Child definition"] --> B["Read child elements"]
    A --> M["Compare element type and merge key"]
    B --> M
    M --> D{"Same type and same key?"}
    D -->|"Yes, mergeable element"| E["Merge contents recursively"]
    D -->|"No matching element"| F["Add parent element to child"]
    D -->|"Non-mergeable"| G["Keep element intact"]
    E --> R["Merged flow definition"]
    F --> R
    G --> R
```

The result serves as the child's flow definition. When a user launches the flow, the engine creates a flow execution from that definition. The merge algorithm belongs to definition building, not dynamic method dispatch per request.

### 2.1. Inheritance Does Not Run Two States Sequentially

Example:

```xml
<view-state id="review" parent="shared-flow#reviewTemplate" />
```

The running state ID in the child is **review**. The parent state **reviewTemplate** only supplies configuration for merging. Users do not pass through a parent state and then enter a child state.

### 2.2. Neither Parent Nor Child Automatically Wins

The question "which value wins?" usually stems from override thinking. In Web Flow, the right questions are:

- Does the element belong to the mergeable group?
- What is its matching key?
- Do parent and child share the same type and key?
- If so, how do their child contents continue merging?
- If not, is the parent element added separately or kept intact?
- Do any special ordering rules apply?

Never deduce the outcome solely from declaration order in the two XML files.

## 3. Scope of the Algorithm

Spring Web Flow has two forms of inheritance:

| Type | Where `parent` Is Declared | Scope |
| --- | --- | --- |
| Flow-level inheritance | **parent** attribute on root **flow** | Merges the configuration of the entire flow |
| State-level inheritance | **parent** attribute on a state | Merges one parent state into one child state |

Flow-level inheritance can use multiple parent flows, listed in order. State-level inheritance permits only one parent state and references it via **flowId#stateId**. Both states must share the same type, such as `view-state` with `view-state`.

Despite differing scopes, when elements are merged, the mergeable/non-mergeable classification and merge keys of the Flow Definition Language remain the foundation for understanding the outcome.

### 3.1. Flow-Level Example

```xml
<flow parent="common-security, common-navigation">
    <!-- Flow configuration -->
</flow>
```

Both parent flows must be resolvable via the registry. The resulting flow is constructed by merging sequentially in the declared order.

### 3.2. State-Level Example

```xml
<view-state id="checkoutReview"
            parent="shared-checkout#reviewTemplate">
    <transition on="confirm" to="completed" />
</view-state>
```

The child state **checkoutReview** receives configuration from the **reviewTemplate** state of the **shared-checkout** flow. A child state cannot inherit from two parent states simultaneously.

## 4. The Merge Algorithm Step by Step

You can read the algorithm in the following sequence:

1. **Locate the parent definition.** The parent flow must be registered in `FlowDefinitionRegistry` like a normal flow.
2. **Read parent and child definitions.** The builder reads elements from both definitions according to the XML structure.
3. **Classify the element.** Determine whether the element belongs to the mergeable or non-mergeable group.
4. **If mergeable, find a corresponding element.** Compare element type and the matching key defined for that type.
5. **If same type and same key, merge recursively.** Contents of both elements are merged; nested child elements follow their own rules.
6. **If no corresponding element exists, add the parent element.** The parent element becomes part of the child definition.
7. **If non-mergeable, preserve intact.** The algorithm does not blend that element's content with a same-named element from the other side.
8. **Apply ordering rules.** Added parent elements usually appear after child elements; `evaluate`, `render`, and `set` actions from the parent are placed at the start.
9. **Finalize the child definition.** The merged definition is validated and used to create executions.

### 4.1. Same Type and Same Key Are Critical

Suppose the parent has:

```xml
<view-state id="review">
    <transition on="cancel" to="cancelled" />
</view-state>
```

And the child has:

```xml
<view-state id="review">
    <transition on="confirm" to="completed" />
</view-state>
```

The two `view-state` elements share the key **id=review**, so they are merged. Their transitions have different keys, so both can coexist in the resulting state.

If the child uses **id=reviewOrder**, that is a different state. The parent's **review** state is not merged into **reviewOrder** merely because both states have the same type.

### 4.2. Without a Match, the Parent Element Is Added

If the parent has an `end-state` that the child does not declare, that `end-state` is added to the child flow. If the parent has a transition event missing from the corresponding child state, the parent transition can become a transition of the resulting state.

This is how shared elements are reused without forcing the child to redeclare everything.

## 5. List of Mergeable Elements and Matching Keys

An element merges with a counterpart only when both type and key match. The table below summarizes the keys per the Spring Web Flow Reference Guide 3.0.2.

| Element | Merge Key | Design Meaning |
| --- | --- | --- |
| **action-state** | **id** | Two `action-state`s with the same ID merge contents |
| **attribute** | **name** | Attributes with the same name merge |
| **decision-state** | **id** | Decision states with the same ID merge |
| **end-state** | **id** | End states with the same ID merge |
| **flow** | Always merged | Parent and child flow contents are merged |
| **if** | **test** | Conditions with the same `test` expression match as keys |
| **on-end** | Always merged | Flow-end hooks are merged |
| **on-entry** | Always merged | State-entry hooks are merged |
| **on-exit** | Always merged | State-exit hooks are merged |
| **on-render** | Always merged | Pre-render hooks are merged |
| **on-start** | Always merged | Flow-start hooks are merged |
| **input** | **name** | Inputs with the same name merge |
| **output** | **name** | Outputs with the same name merge |
| **secured** | Its attributes | `secured` elements with the same matching attributes merge |
| **subflow-state** | **id** | Subflow states with the same ID merge |
| **transition** | **on** and **on-exception** | Transitions are matched by event or exception event |
| **view-state** | **id** | View states with the same ID merge |

### 5.1. Merge Keys Are Not All Attributes of an Element

For example, the key of a `view-state` is **id**. Attributes like `view`, `model`, or nested hooks are not keys deciding which states match. Whenever two `view-state`s share the same ID, the builder proceeds to merge their contents.

Similarly, a `transition` is identified by **on** and **on-exception**. Do not treat **to** as a merge key just because it determines the target state.

### 5.2. Elements Without Matching Keys Do Not Merge into One

If two `view-state`s have different IDs, they remain two separate elements. If two `input`s have different names, both can appear in the result. A parent element finding no element of the same type and key in the child is added as a new element.

## 6. Non-Mergeable Elements Are Preserved Intact

Per Reference Guide 3.0.2, the following elements do not have their contents merged:

| Element | Why Pay Attention |
| --- | --- |
| **bean-import** | Do not assume the child replaces the parent's import list |
| **evaluate** | Individual `evaluate` actions are kept intact |
| **exception-handler** | Not a handler-override-by-name mechanism |
| **persistence-context** | Persistence context configuration is not automatically merged |
| **render** | Individual `render` actions are kept intact |
| **set** | Individual `set` actions are kept intact |
| **var** | Flow variables do not merge by name like `input`/`attribute` |

**Non-mergeable does not mean discarded.** Elements from parent or child are kept intact in the resulting definition without being combined by an element-level merge.

### 6.1. Do Not Use var to Override a Parent Variable

For example, suppose the parent has:

```xml
<var name="checkoutDraft"
     class="com.example.checkout.CheckoutDraft" />
```

And the child also declares:

```xml
<var name="checkoutDraft"
     class="com.example.checkout.CustomCheckoutDraft" />
```

You must not assume the second declaration replaces the first. **var** is non-mergeable, so the two declarations are not merged into a single variable. Depending on definition structure and builder validation, duplicate declarations can fail to build the flow or yield unintended configuration.

Design a single owner for each flow variable. If a child needs a different type, use a distinct variable name, a shared factory/service, or another tested inheritance design.

### 6.2. Exception Handlers Do Not Override by Name

If both parent and child declare `exception-handler`, do not assume the child handler replaces the parent handler. This element is non-mergeable. Inspect all exception handling after building the definition; avoid duplicate or conflicting declarations.

### 6.3. Evaluate, Render, and Set Do Not Combine into One Action

These actions are non-mergeable elements. If both parent and child declare actions in the same spot or for the same purpose, they remain separate according to ordering rules rather than merging into a single expression.

## 7. Recursive Merging Inside Parent and Child Elements

When two mergeable elements share the same type and key, the algorithm does not simply pick one side. It proceeds into nested child elements.

For example, two `view-state`s with the same ID can contain:

- `on-entry`,
- `on-exit`,
- `on-render`,
- `transition`,
- binders or other `view-state` configuration.

Nested elements follow their own rules. For instance:

- **on-entry** always merges.
- **transition** merges by **on** and **on-exception**.
- **evaluate** actions inside the structure remain separate actions rather than collapsing into a single expression.

```mermaid
flowchart TD
    A["view-state id=review in parent"] --> C["Merge with view-state id=review in child"]
    B["view-state id=review in child"] --> C
    C --> D["Inspect on-entry"]
    C --> E["Inspect transition"]
    C --> F["Inspect state attributes"]
    D --> G["on-entry always merges"]
    E --> H["Match keys on / on-exception"]
    F --> I["Follow corresponding element rules"]
    G --> J["Resulting state"]
    H --> J
    I --> J
```

### 7.1. Example of Two States with the Same ID

Parent:

```xml
<view-state id="review"
            view="/WEB-INF/views/shared/review.jsp">
    <on-entry>
        <evaluate expression="auditService.recordReviewOpened()" />
    </on-entry>
    <transition on="cancel" to="cancelled" />
</view-state>
```

Child:

```xml
<view-state id="review">
    <on-entry>
        <evaluate expression="checkoutService.prepareReview(order)" />
    </on-entry>
    <transition on="confirm" to="completed" />
</view-state>
```

Because both `view-state`s share the same ID, their configurations merge. The resulting state has the view configuration from the parent, both sets of `on-entry` behaviors, and transitions for different events.

The `evaluate` actions remain separate actions. Parent action ordering rules are explained in the next section.

### 7.2. Nested Elements with Matching Keys Continue Merging

If both parent and child declare transition **on=cancel**, they are two transitions with the same key. The algorithm merges the transitions and inspects nested contents. Do not assign two different targets to the same event and expect the child to override the parent's target.

If cancel behavior must differ across child flows, separate the events or design a cleaner parent state to avoid conflicts.

## 8. Element Order After Merging

Ordering rules are a vital part of the algorithm because some actions depend on the results of other actions.

Per the Web Flow documentation:

- In most cases, parent elements are appended after child elements.
- **evaluate**, **render**, and **set** actions from the parent are an exception; they are prepended at the start.
- Putting parent actions first enables results created by the parent to be consumed by child actions.

### 8.1. Action Order Example

Parent:

```xml
<view-state id="review">
    <on-entry>
        <evaluate expression="contextService.loadDefaults()"
                  result="flowScope.defaults" />
    </on-entry>
</view-state>
```

Child:

```xml
<view-state id="review">
    <on-entry>
        <evaluate expression="checkoutService.prepareReview(order, defaults)" />
    </on-entry>
</view-state>
```

Because the `evaluate` action from the parent is prepended, the default-loading action can run before the child's action. That is how a parent supplies shared data for child extensions.

### 8.2. Do Not Guess Execution Order from XML File Order

The order in which parent and child files are written is not an execution rule. Rely on the merge algorithm and verify with flow tests.

If two actions depend on one another, make the order explicit by placing actions in appropriate hooks or consolidating tightly ordered logic into a service method with a clear contract. Never rely on accidental ordering from file layout.

### 8.3. Side Effects in Inherited Hooks

A merged `on-entry` can cause both the parent action and child action to run when the state is entered. When the user returns to that state, hooks can run again per the normal lifecycle.

Do not place payments, emails, or non-idempotent order creation inside a shared hook unless all child flows share identical semantics. Prefer read/preparation actions or services with clear idempotency.

## 9. Transitions: Event Keys and Conflict Risks

Transitions are mergeable elements keyed by **on** and **on-exception**. That means transitions are matched based on the event ID or exception event they handle.

Parent:

```xml
<view-state id="review">
    <transition on="cancel" to="cancelled" />
</view-state>
```

The child can add its own event:

```xml
<view-state id="review">
    <transition on="confirm" to="completed" />
</view-state>
```

The two transitions have different keys, so both can exist in the merged state.

### 9.1. Same Event, Different Target Is Not Override

For example, the parent declares:

```xml
<transition on="cancel" to="cancelled" />
```

The child declares:

```xml
<transition on="cancel" to="returnToCart" />
```

Do not treat the child transition as an instruction replacing the parent transition. Because transitions merge by event key, this is a potentially conflicting merge point. The documentation does not define it as Java-style target overriding. Avoid declaring two different targets for the same event unless you have verified the builder output and actual runtime behavior.

Safe design:

- Parent provides shared events with the same meaning across all children.
- Child adds distinct events where behavior differs.
- If `cancel` must target different states, omit that `cancel` transition from the shared parent.
- Run tests on the merged child definition to verify each event leads only to the intended behavior.

### 9.2. Exception Transitions Also Have Keys

Transitions can be declared by exception:

```xml
<transition on-exception="com.example.PaymentException"
            to="paymentFailed" />
```

If parent and child handle the same exception type, they share the same `on-exception` key. Do not rely on the child overriding the parent's exception handler. Design a single owner for that exception's behavior, or separate exception types/outcomes by clear responsibility.

## 10. Lifecycle Hooks That Always Merge

The following hooks are documented as mergeable and always merge:

- **on-start**
- **on-entry**
- **on-render**
- **on-exit**
- **on-end**

This is helpful when a parent flow needs shared behavior and a child needs to add its own behavior.

| Hook | Scope | Design Question |
| --- | --- | --- |
| `on-start` | When the flow starts | What context does the parent prepare for all children? |
| `on-entry` | When entering a state | Can parent and child actions run together? |
| `on-render` | Before rendering a view | Will any action rerun repeatedly on re-render? |
| `on-exit` | When leaving a state | Does cleanup in the parent affect the child? |
| `on-end` | When the flow ends | Must any side effect be idempotent? |

### 10.1. `on-render` Can Run Multiple Times

If a parent adds a shared `on-render`, every child inherits that hook. Re-rendering a view due to validation failures, Ajax, or refreshes can rerun the hook. Thus, shared hooks should favor loading data or preparing presentation state.

### 10.2. `on-start` in Flow-Level Inheritance

When both parent and child have `on-start`, the two parts merge. If a child action needs data prepared by the parent, place the parent action in the appropriate section and test execution order. `evaluate`/`render`/`set` actions from the parent follow the prepending rule during merging.

### 10.3. Shared Hooks Need a Contract

A parent hook should make minimal assumptions:

- Does not depend on variables that exist in only one child.
- Does not require services specific to a single flow.
- Can run safely in every inheriting child.
- Behaves safely when the state/flow is re-entered or re-rendered.
- Is tested in at least one representative child plus children with notable differences.

## 11. Non-Mergeable Elements and Avoiding Duplicate Declarations

Because non-mergeable elements are kept intact, they need a clear ownership convention.

### 11.1. `var`

Place a flow variable in the flow responsible for managing its lifecycle. Do not use a `var` declaration in the child to replace a same-named `var` in the parent.

### 11.2. `exception-handler`

Do not declare the same handler in both parent and child expecting the child handler to win. For shared exception handling, organize it in a service/action or appropriate flow structure and inspect the post-merge definition.

### 11.3. `persistence-context`

Persistence contexts do not merge automatically. Avoid declaring contexts in both parent and child without understanding the lifecycle and persistence configuration used by the flow.

### 11.4. `bean-import`

Bean imports are preserved intact. Do not expect an import in the child to alter or filter imports in the parent. Verify imported resources and how the registry/build context loads them.

### 11.5. `evaluate`, `render`, `set`

These actions are kept separate. If both parent and child need the same behavior, place the action in the right hook and determine order explicitly rather than copying the action and hoping the algorithm deduplicates them.

## 12. Flows Inheriting Multiple Parents: Order Matters

Flow-level inheritance lets you list multiple parents:

```xml
<flow parent="common-a, common-b">
    <!-- Child flow -->
</flow>
```

The process executes in order:

1. Merge parent **common-a** with the child.
2. Treat the result of the first merge as the child for the next step.
3. Merge that result with parent **common-b**.
4. Continue along the parent list.

Because each prior merge result becomes the input to the next merge, parent ordering can affect the final structure, particularly when parents share elements of the same type and key.

### 12.1. Do Not Treat Multiple Parents as Commutative Addition

Two configurations:

```xml
<flow parent="common-security, common-navigation">
    <!-- Flow configuration -->
</flow>
```

and

```xml
<flow parent="common-navigation, common-security">
    <!-- Flow configuration -->
</flow>
```

must not be assumed equivalent by default. Order parents intentionally and test every intersection point.

### 12.2. Avoid Two Parents Defining Conflicting Policies

If two parents both supply a **cancel** transition with different targets, or declare actions with side effects, the child receives a confusing configuration. Split parent responsibilities or create a composite parent with a single contract.

### 12.3. State-Level Inheritance Has No Multiple Parents

A state can reference only one parent state:

```xml
<view-state id="shipping"
            parent="common-address#addressForm" />
```

Do not specify a comma-separated list of `flowId#stateId` values. If you need multiple configuration sources, consider flow-level inheritance, composition with subflows, or extracting shared parts into services/view fragments.

## 13. Resource Paths in Parent Flows

The Spring Web Flow documentation notes that **relative paths to external resources in a parent flow may be resolved relative to the child flow after merging**. If parent and child reside in different directories, relative paths can point to the wrong place.

Parent:

```xml
<view-state id="review"
            view="review.jsp" />
```

Suppose the parent flow lives in:

```text
/WEB-INF/flows/shared/
```

And the child flow lives in:

```text
/WEB-INF/flows/checkout/
```

After merging, the parent's relative path may be interpreted relative to the child's directory. Therefore, shared resources should be declared using absolute paths or stable logical view IDs:

```xml
<view-state id="review"
            view="/WEB-INF/views/shared/review.jsp" />
```

Apply the same principle to external resources like templates, views, and configuration files referenced from flows. Never use relative paths when parent and child sit in different directories without checking how your resolver handles them.

## 14. Complete Example: Parent Providing a Shared Review State

Suppose multiple checkout flows need the same review screen, the same entry audit, and the same cancel event. Each child adds data-preparation behavior and a confirm event.

### 14.1. Parent Flow: `shared-review.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <view-state id="review"
                view="/WEB-INF/views/shared/review.jsp">
        <on-entry>
            <evaluate expression="auditService.recordReviewOpened()" />
        </on-entry>
        <transition on="cancel" to="cancelled" />
    </view-state>

    <end-state id="cancelled" />
</flow>
```

The parent provides the `review` view, audit hook, and `cancel` transition. The parent flow must be registered in `FlowDefinitionRegistry` under ID **shared-review**.

### 14.2. Child Flow: `checkout.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      parent="shared-review"
      xsi:schemaLocation="
          http://www.springframework.org/schema/webflow
          https://www.springframework.org/schema/webflow/spring-webflow.xsd">

    <var name="order"
         class="com.example.checkout.OrderDraft" />

    <view-state id="review">
        <on-entry>
            <evaluate expression="checkoutService.prepareReview(order)" />
        </on-entry>
        <transition on="confirm" to="completed" />
    </view-state>

    <end-state id="completed" />
</flow>
```

The child declares a `review` state with the same ID as the parent so they merge. It adds an `on-entry` action and a `confirm` transition. The `cancelled` end-state from the parent is added to the child flow; `completed` belongs to the child.

### 14.3. Expected Post-Merge Result

The **review** state in the child definition has:

- View `/WEB-INF/views/shared/review.jsp` from the parent.
- Both parent and child `on-entry` hooks.
- Transition **cancel → cancelled** from the parent.
- Transition **confirm → completed** from the child.

The `evaluate` actions remain separate actions. The `evaluate` action from the parent is prepended according to action ordering rules so the parent action can prepare context for the child action if there is a data dependency.

### 14.4. What This Example Does Not Do

- Does not create a separate flow execution for the parent.
- Does not run the parent state and then transition to a child state.
- Does not share the `order` object across all child flows.
- Does not allow the parent's `cancel` transition to be overridden.
- Does not collapse `on-entry` into a single action.

## 15. Designing Parent/Child to Avoid Conflicts

A well-designed parent provides shared configuration with a stable contract. Children extend it via elements with distinct keys or non-conflicting additions.

### 15.1. What Belongs in the Parent

- Shared states with identical meaning across all children.
- Shared transitions with identical events and outcomes.
- Shared data-reading or auditing hooks.
- Shared attributes/inputs/outputs with stable contracts.
- Uniformly applied security configurations.

### 15.2. What Belongs in the Child

- Target states specific to each process.
- Transitions whose meaning differs by business flow.
- Flow-specific variables and models.
- Service actions with specialized dependencies.
- Distinct views when a parent view cannot be shared.

### 15.3. Conflicts to Avoid

| Conflict | Why Dangerous | Design Approach |
| --- | --- | --- |
| Same transition event, different target | Transitions merge by event key, not override | Use distinct events or remove transition from parent |
| Same state ID, different views | Both states will merge | Keep shared view in parent or use distinct state IDs |
| Same `var` name in parent and child | `var` is non-mergeable | Declare in only one place |
| Same `exception-handler` on both sides | Does not merge into an override | Organize exception handling in one place with a clear contract |
| Multiple side-effect actions in shared hook | Both parent and child actions may execute | Extract services, enforce idempotency, and test ordering |
| Relative resource path in parent | May resolve relative to child flow | Use absolute or logical resource IDs |
| Two parents providing differing policies | Merge order makes structure confusing | Split parents by responsibility, fix ordering |

## 16. Testing Merge Results

Do not check only parent XML and child XML individually. What must be proven is that the **post-merge child definition** has the right states, transitions, actions, and resources.

### 16.1. Checking Registry and Parent Lookup

- The parent flow is registered with the right ID.
- The child references the exact parent ID.
- For state-level inheritance, the state ID after `#` exists.
- Parent and child states share the same type.
- All referenced resources resolve properly.

### 16.2. Checking Mergeable Elements

| Test Case | What to Verify |
| --- | --- |
| Parent and child have `view-state` with same ID | Single resulting state contains merged config |
| Parent has `cancel` transition, child has `confirm` | Both events are present |
| Parent and child both have `on-entry` | Both behaviors exist in the right order |
| Parent has an `end-state` missing from child | Parent end-state is added to child |
| Parent and child have `input` with same name | Input merges by `name` key |
| Parent and child have transition with same `on` | Transition contents merge by key; do not assume override |
| Two parents have elements with same key | Result follows declared parent order |

### 16.3. Checking Non-Mergeable Elements

- Do not rely on a child `var` declaration to replace a parent `var`.
- Do not assume a child `exception-handler` replaces a parent `exception-handler`.
- Do not assume `evaluate`/`set`/`render` collapse into one action.
- Confirm the builder accepts the configuration without duplicate elements causing errors.

### 16.4. Checking Action Ordering

Write tests recording the invocation order of parent and child actions. Verify that `evaluate`/`render`/`set` from the parent are prepended per merge rules. If one action depends on another's result, test state re-entry as well.

### 16.5. Testing Flow Execution

Once the definition builds:

1. Launch the child flow.
2. Verify the initial state is correct.
3. Fire events inherited from the parent.
4. Fire events specific to the child.
5. Verify the end-state and outputs.
6. Test behavior on invalid events.
7. Verify action exceptions/side effects per contract.

For XML flow tests, use Spring Web Flow's test support such as `AbstractXmlFlowExecutionTests` and register parent resources in the test fixture when testing child inheritance. How resources are wired depends on the test harness and framework version; the goal is to test the merged definition rather than merely parsing the child file.

## 17. Common Errors and Diagnosis

| Symptom | Possible Cause | How to Check |
| --- | --- | --- |
| Child lacks expected parent state | Parent unregistered or wrong ID | `FlowRegistry` IDs and `parent` reference |
| Child state missing transition | Unexpected event key or different state ID | State ID, `on`/`on-exception` |
| Child view not used | Same state ID caused merge, not override | View ID and parent/child structure |
| Transition goes to unexpected target | Same event key has conflicting targets | Compare both transitions and test definition |
| Duplicate variable | `var` is non-mergeable | Declare flow variable in one place |
| Exception handler runs unexpectedly | Handler is not overridden by merge | Inspect all handlers in parent and child |
| Action runs twice | Both parent and child define action/hook | Check `on-entry`/`on-render` and ordering |
| Child action misses parent data | Wrong order or parent action in wrong hook | Test `evaluate`/`render`/`set` order |
| View resource fails to resolve | Parent relative path shifted context | Use absolute or logical view ID |
| Two parents yield confusing config | Parent order or key collision | Parent list order and merge keys |
| Definition fails to build | Invalid XML, missing parent, or invalid merged config | Builder exception and registry |
| State-level inheritance fails | Mismatched state types or bad parent state ID | Check state types and `flowId#stateId` |

### 17.1. Debugging Sequence

1. Verify the exact child and parent files.
2. Verify the parent flow ID in the registry.
3. Verify the parent state ID if using state-level inheritance.
4. Compare element types and merge keys.
5. Classify elements as mergeable or non-mergeable.
6. Check child elements sharing the same keys and parent elements added separately.
7. Check action order.
8. Check resource paths.
9. Run flow execution tests to verify events and outcomes.

Read builder errors before modifying the runtime executor. Most merge errors occur while building the flow definition, so changing the execution repository or HTTP adapter will not fix the root cause.

## 18. Checklist and Self-Practice Questions

### Pre-Inheritance Checklist

1. Decide whether you are using flow-level or state-level inheritance.
2. Ensure the parent flow is registered in the registry.
3. If inheriting a state, specify only one parent state of the same type as the child.
4. For every element to be shared, look up its merge key.
5. Never rely on Java-style override for attributes or transitions.
6. Avoid duplicate `var`, `exception-handler`, and `persistence-context` declarations.
7. Determine the order of `evaluate`/`render`/`set` actions from the parent.
8. Use absolute resource paths for resources in the parent.
9. With multiple parents, fix ordering and avoid conflicting shared keys.
10. Test the post-merge child definition and key events.

### Self-Practice Questions

1. Why is Web Flow inheritance not Java-style override?
2. Which two conditions cause two mergeable elements to merge together?
3. If a parent has an `end-state` not declared by the child, what happens?
4. What is the merge key of `view-state` and `action-state`?
5. Based on which attributes are `transition` elements merged?
6. Which hooks always merge?
7. Why does `var` belong to the non-mergeable group?
8. Does non-mergeable mean the element is dropped from the resulting definition?
9. Why do `evaluate`/`render`/`set` from a parent follow special ordering?
10. If both parent and child declare a `cancel` transition with different targets, why should you not expect the child to override?
11. In what order are multiple parent flows merged?
12. Can state-level inheritance reference multiple parent states?
13. Why can a relative view path in a parent fail after merging?
14. What should you test to prove a merge result is valid?
15. Why is testing each XML file separately insufficient?

## References

- [Spring Web Flow 3.0.2 Reference Guide — Flow Inheritance](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_flow_inheritance)
- [Spring Web Flow 3.0.2 Reference Guide — Inheritance Algorithm](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_inheritance_algorithm)
- [Spring Web Flow 3.0.2 Reference Guide — Mergeable Elements](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_mergeable_elements)
- [Spring Web Flow 3.0.2 Reference Guide — Non-mergeable Elements](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_non_mergeable_elements)
- [Spring Web Flow 3.0.2 Reference Guide — Flow Registry](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_flow_registry_options)
- [Spring Web Flow 3.0.2 Reference Guide — Testing Flows](https://docs.spring.io/spring-webflow/docs/3.0.2/reference/#_testing_flows)

These examples use the XML Flow Definition Language of Spring Web Flow 3.0.x. When applying them in a project, verify your exact version, XML schemas, registry IDs, parent configurations, and flow builder output. Merging is a definition-building rule; it does not automatically create transactions, share flow executions, or guarantee idempotent business operations.
