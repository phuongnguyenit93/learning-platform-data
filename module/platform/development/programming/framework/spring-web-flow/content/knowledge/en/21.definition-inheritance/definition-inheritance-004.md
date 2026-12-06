# Multiple Parent Flows and Merge Order in Spring Web Flow

## Learning Objectives

In Spring Web Flow, a **flow definition** describes a web journey consisting of states, events, transitions, subflows, and end points. When multiple journeys share common rules such as cancellation, error handling, or a review screen, **flow inheritance** lets you reuse definitions without duplicating XML.

Unlike Java classes, **a child flow can inherit from multiple parent flows**. However, this is not a mechanism where "the child overrides everything from the parent." Elements are **merged** according to specific matching keys and an algorithm; the order in which parent flows are declared matters.

After this lesson, you will be able to:

1. Declare multiple parents using `parent="flowA, flowB"` at the **flow level**.
2. Explain the application order: starting from the child flow, merging each parent sequentially from left to right.
3. Distinguish **mergeable** and **non-mergeable** elements, and understand rules for matching IDs, names, and events.
4. Recognize the ordering exception: inherited actions such as `<evaluate>`, `<set>`, and `<render>` are typically **prepended** to the action list.
5. Analyze collisions between multiple parents, especially when sharing state IDs, transition events, or `on-start`/`on-render` hooks.
6. Register parent flows in `FlowRegistry`, use `abstract="true"`, and avoid relative view/resource path errors.
7. Design a test matrix to verify that the merged flow structure, navigation, security, and error handling are truly correct.

## 1. Why Might a Flow Need Multiple Parents?

Suppose a system has flows for **account registration**, **appointment booking**, and **purchasing**. Each process has its own logic, yet all need:

- A `cancel` event to terminate the journey safely.
- Shared transitions for navigation or error recovery.
- A guidance/review screen used in multiple places.
- Certain hooks to prepare data or attach tracking information.

If all of these declarations are copied into each flow, changing cancel behavior or adjusting a transition requires updating many places. Inheritance lets you package those shared pieces into **parent flows** and combine them in **child flows**.

```mermaid
flowchart TD
    A["common-cancel\nParent flow: cancel and end-state"] --> C["checkout\nChild flow"]
    B["common-review\nParent flow: review state"] --> C
    C --> D["enterDetails → review → save → completed"]
    C --> E["cancel → cancelled"]
```

This example is **definition composition**, not invoking each parent flow as a subflow. When the application builds `checkout`, configuration from the parents is merged into the resulting definition. Users do not sequentially "run `common-cancel` then `common-review`."

### How Does Flow Inheritance Differ from Subflows?

| Criterion | Flow Inheritance | `subflow-state` |
| --- | --- | --- |
| When combined | When building the flow definition | When an execution enters the subflow |
| Purpose | Share states, transitions, hooks, configuration | Call a sub-journey with inputs/outputs and outcome |
| Example syntax | `<flow parent="common-cancel,common-review">` | `<subflow-state id="verify" subflow="identityFlow">` |
| Execution lifecycle | Inherited elements belong to the same resulting flow definition | Subflow has an execution context within the subflow call relationship |
| Key focus | Merge algorithm and key collisions | Passing input/output, end-states, and returning to the parent flow |

If the requirement is to **call an independent business step with its own inputs/outputs**, consider a subflow. If the requirement is to **blend shared configuration** into multiple flows, inheritance is the right fit.

## 2. Multiple-Parent Syntax and Prerequisites

Per Spring Web Flow 3.x, the `parent` attribute on the root `<flow>` element holds a **comma-separated list of flow IDs**:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      parent="common-cancel, common-review">

    <!-- States specific to the child flow -->

</flow>
```

Here:

- `common-cancel` is the **first parent flow**.
- `common-review` is the **second parent flow**.
- The order is the **definition merge order**, not the order of steps a user walks through.
- Each name must correspond to a **registered flow ID**, not a Java class name or a view name.

### Parent Flows Must Be Registered

Spring Web Flow must be able to look up the parent flows in `FlowRegistry`. Example application context with `webflow` and `beans` namespaces:

```xml
<webflow:flow-registry id="flowRegistry">
    <webflow:flow-location
        path="/WEB-INF/flows/shared/common-cancel.xml"
        id="common-cancel" />

    <webflow:flow-location
        path="/WEB-INF/flows/shared/common-review.xml"
        id="common-review" />

    <webflow:flow-location
        path="/WEB-INF/flows/checkout/checkout.xml"
        id="checkout" />
</webflow:flow-registry>
```

`webflow:flow-registry` is **Spring application context** configuration, whereas `parent` inside `<flow>` is **flow definition** configuration. This example focuses on registration and inheritance; full HTTP integration also requires `FlowExecutor` and the appropriate Spring MVC components.

### Using `abstract="true"` for Flows Acting Only as Parents

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      abstract="true">
    <!-- Reusable configuration -->
</flow>
```

A parent flow containing only shared fragments may not form a complete journey. Marking `abstract="true"` prevents running that flow directly: according to the Spring Web Flow documentation, attempting to execute an abstract flow results in a `FlowBuilderException`.

**Do not confuse "registered" with "should be user-accessible."** A parent flow must still appear in the registry so it can be referenced when building child flows, yet it can be marked abstract if it is not intended to run standalone.

## 3. Core Concept: Merge Order with Multiple Parents

Suppose:

```xml
<flow parent="A, B, C">
    <!-- Child flow's own contents -->
</flow>
```

The flow-level algorithm proceeds in order:

```text
M0 = initial child definition
M1 = merge(M0, A)
M2 = merge(M1, B)
M3 = merge(M2, C)
Result = M3
```

**The result of each merge becomes the "child" for the next merge.** Thus, B does not merge directly onto the original child with everything combined at the end; B merges into a structure that **has already received contents from A**. C then merges into the structure containing both A and B.

```mermaid
flowchart LR
    M0["Original child"] --> M1["Merge with A"]
    A["Parent A"] --> M1
    M1 --> M2["Merge with B"]
    B["Parent B"] --> M2
    M2 --> M3["Merge with C"]
    C["Parent C"] --> M3
    M3 --> R["Resulting flow definition"]
```

### Note: Merge Order Differs from Action Execution Order

A common misconception: "Declaring `A, B, C` means everything from A always runs before B, and then C."

That is **not generally true**, because the algorithm follows **element insertion position** rules:

- For **most ordinary elements**, content from a parent not yet present in the child is appended **after** the existing list.
- For actions such as **`evaluate`, `render`, and `set`**, action content from the parent is added **to the beginning** of the existing action list.
- For elements with matching keys, Web Flow attempts to **merge into the existing element** rather than replacing the entire element.

Therefore, distinguish between **the processing order of parent flows** and **the final order of each content type**. In particular, inherited actions can appear in the reverse order of the parent list due to prepending.

## 4. Merge Rules: Not Java-Style Override

The Spring Web Flow documentation defines two groups:

1. **Mergeable:** if two elements have the same type and matching key, they attempt to merge their contents; if no element shares the key, the parent's element is added to the child.
2. **Non-mergeable:** contents are not blended into a matching element; elements are kept intact as separate elements when added to the resulting structure.

### 4.1. Key Mergeable Elements

| Element | Key Used for Matching |
| --- | --- |
| `<flow>` | Always merged when a parent–child relationship is declared |
| `<view-state>` | `id` |
| `<action-state>` | `id` |
| `<decision-state>` | `id` |
| `<subflow-state>` | `id` |
| `<end-state>` | `id` |
| `<transition>` | Pair of `on` and `on-exception` |
| `<if>` | `test` |
| `<input>` | `name` |
| `<output>` | `name` |
| `<attribute>` | `name` |
| `<secured>` | `attributes` |
| `<on-start>`, `<on-end>` | Always merged |
| `<on-entry>`, `<on-exit>`, `<on-render>` | Always merged in their respective contexts |

For `<transition>`, do not look only at the `on` attribute: **`on-exception` also participates in the matching key** per the algorithm. This matters when a flow has both event-based transitions and exception-handling transitions.

### 4.2. Non-Mergeable Elements

Per the documentation, the following elements do not merge into a single element merely because their contents look similar:

```text
bean-import
evaluate
exception-handler
persistence-context
render
set
var
```

For example, if both parent and child declare two distinct `<evaluate>` elements inside `<on-start>`, both actions **can coexist** in the list after merging. That is why order and side effects matter: you must not assume a parent action disappears when the child defines its own action.

**Warning:** "Non-mergeable" does not mean every duplicate-name combination is valid at runtime. If two `var` elements or two bean imports create conflicts or unsatisfied dependencies, the merged structure may still fail to build or run properly. Always test the merged flow definition.

### 4.3. Merging Descends into Child Elements

Suppose both parent and child flows have `view-state id="review"`:

```xml
<!-- Parent -->
<view-state id="review">
    <transition on="back" to="enterDetails" />
</view-state>
```

```xml
<!-- Child -->
<view-state id="review">
    <transition on="confirm" to="saveOrder" />
</view-state>
```

Because they share the `view-state` type and the same `id`, they **do not become two separate `review` states**. Web Flow attempts to merge their contents; the result contains both the `back` and `confirm` transitions whose keys do not collide.

```text
review (after merge)
  ├── on="confirm" → saveOrder
  └── on="back"    → enterDetails
```

When two branches use **the same event or state ID with different meanings**, you cannot assume one side will completely overwrite the other. Inspect all merged actions, transitions, attributes, and security rules before treating the resulting flow as valid.

## 5. Practical Example: Two Parent Flows and One Checkout Flow

We construct three independent definition files. The XML snippets below are **learning examples**, not three files being created in the repository. Only this Markdown lesson and its corresponding YAML metadata are the work items of STEP 4.

### 5.1. Parent A: `common-cancel.xml`

Defines a shared cancellation mechanism:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      abstract="true">

    <global-transitions>
        <transition on="cancel" to="cancelled" />
    </global-transitions>

    <end-state id="cancelled" />
</flow>
```

Parent A defines a **global transition** `cancel` and an end-state `cancelled`. When inherited, child flows must ensure cancellation rules align with business logic. `global-transitions` applies to the flow's views per Web Flow's mechanism; local transitions on the same event and special conditions must be checked separately.

### 5.2. Parent B: `common-review.xml`

Defines a shared review state:

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      abstract="true">

    <view-state id="review"
                view="/WEB-INF/views/shared/review.jsp">
        <transition on="back" to="enterDetails" />
    </view-state>
</flow>
```

Parent B establishes an **implicit contract** for child flows:

- The child flow must provide an `enterDetails` state so the `back` transition has a valid target.
- The `/WEB-INF/views/shared/review.jsp` view must exist or be handled appropriately by the resolver.
- The shared template must know what data will be supplied to the review screen.

The view path is intentionally written **absolute from the webapp root**. When a flow definition is merged into a child flow in another directory, relative resource paths declared in the parent may be re-evaluated relative to the child flow's location.

### 5.3. Child Flow: `checkout.xml`

```xml
<?xml version="1.0" encoding="UTF-8"?>
<flow xmlns="http://www.springframework.org/schema/webflow"
      xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance"
      xsi:schemaLocation="http://www.springframework.org/schema/webflow
                          https://www.springframework.org/schema/webflow/spring-webflow.xsd"
      parent="common-cancel, common-review">

    <on-start>
        <evaluate expression="checkoutFlowService.newDraft()"
                  result="flowScope.orderDraft" />
    </on-start>

    <view-state id="enterDetails"
                view="/WEB-INF/views/checkout/details.jsp"
                model="orderDraft">
        <transition on="next" to="review" />
    </view-state>

    <!-- Same ID as review in Parent B, so transitions merge. -->
    <view-state id="review"
                view="/WEB-INF/views/shared/review.jsp">
        <transition on="confirm" to="saveOrder" />
    </view-state>

    <action-state id="saveOrder">
        <evaluate expression="checkoutCommandService.submit(orderDraft)" />
        <transition on="success" to="completed" />
    </action-state>

    <end-state id="completed" />
</flow>
```

In this example, the beans `checkoutFlowService` and `checkoutCommandService`, the `orderDraft` DTO, the JSPs, and Spring MVC configuration are application components that must be provided. The `submit` snippet depicts the success save path; a production system must verify permissions, pricing, inventory, duplicate-submission prevention, and business/transaction error handling before reaching `completed`.

### 5.4. Step-by-Step Interpretation of Each Merge

| Stage | Added Structure | Outcome |
| --- | --- | --- |
| **M0 — Original child** | `enterDetails`, `review` with `confirm`, `saveOrder`, `completed` | Basic checkout flow |
| **M1 — Merge parent `common-cancel`** | Global transition `cancel`, end-state `cancelled` | Checkout can end via cancellation |
| **M2 — Merge parent `common-review`** | State `review` matches ID; parent's `back` transition does not collide with child's `confirm` | `review` has both Back and Confirm |

**Resulting behavior after merging**:

```text
enterDetails
  ├── next → review
  └── cancel → cancelled       [inherited global transition]

review
  ├── back → enterDetails      [from common-review]
  ├── confirm → saveOrder      [from checkout]
  └── cancel → cancelled       [inherited global transition]

saveOrder
  └── success → completed
```

`review` here is **one state** with merged transitions, not two consecutive `review` screens. When the user clicks Back, they return to `enterDetails` within the **same checkout flow**, without opening an execution of `common-review`.

### 5.5. What If We Reverse the Order of the Two Parents?

```xml
<flow parent="common-review, common-cancel">
```

In the example above, the two parents supply different parts and do not compete on the same keys, so the expected paths remain identical. However, **you must not infer that reversing order is always safe**. If later both parents contribute actions to `on-start`, declare the same state/transition, or depend on a variable prepared by the other parent, the merged result and execution order can change.

Therefore, changing the `parent` order is a potentially impactful configuration change that warrants review and testing rather than treating it as string reformatting.

## 6. Important Exception: Parent Actions Are Prepended

The Web Flow documentation explains that **most** new elements from a parent are appended after existing elements. However, `evaluate`, `render`, and `set` actions from a parent are added **at the start** of the action list so that preparation done by the parent can be used by the child's actions.

This is the easiest source of bugs when multiple parents use `on-start`, `on-entry`, or `on-render`.

### 6.1. Thought Experiment with Three Flows

Parent A:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      abstract="true">
    <on-start>
        <evaluate expression="traceService.record('A')" />
    </on-start>
</flow>
```

Parent B:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      abstract="true">
    <on-start>
        <evaluate expression="traceService.record('B')" />
    </on-start>
</flow>
```

Child:

```xml
<flow xmlns="http://www.springframework.org/schema/webflow"
      parent="A, B">
    <on-start>
        <evaluate expression="traceService.record('CHILD')" />
    </on-start>
    <!-- Actual states of the child flow -->
</flow>
```

`traceService.record(...)` in the snippet is a hypothetical bean recording a marker to observe ordering; real auditing does not have to be implemented this way.

Because `on-start` containers merge and `<evaluate>` elements from a parent are **prepended**, we can trace:

| Merge Step | Action List After That Step |
| --- | --- |
| Initial child | `CHILD` |
| Merge A into Child | `A → CHILD` |
| Merge B into previous result | `B → A → CHILD` |

Thus, with this exact structure, **the resulting order of `on-start` actions is B, A, CHILD** even though the parent list says `A, B`. This does not contradict the fact that **parent A is processed before B**: the second merge still places B's actions at the front of the list already containing A.

**Do not generalize that every element from B runs before A.** This rule applies to how **actions** are inserted. States, transitions, and other element groups follow their own merge/ordering rules.

### 6.2. Multiple Actions Within the Same Parent

If A has two actions ordered `A1, A2`, prepending still preserves A's **internal** order under standard merge mechanics. After merging B, group B may sit before group A, while each group retains its own order.

```text
Initial child: C1, C2
After A:       A1, A2, C1, C2
After B:       B1, B2, A1, A2, C1, C2
```

This is why you should not design fragile implicit dependencies like "Parent B needs data set by Parent A in `on-start`" and rely solely on `parent="A, B"`. When a strict order is required, **place the initialization sequence inside an explicit orchestration service**, or refactor so parents do not depend on one another.

### 6.3. Risk When Writing to the Same Variable

Example you should not assume is safe:

```xml
<!-- In A -->
<on-start>
    <set name="flowScope.mode" value="'standard'" />
</on-start>
```

```xml
<!-- In B -->
<on-start>
    <set name="flowScope.mode" value="'strict'" />
</on-start>
```

If both actions coexist, the final value depends on execution order. Changing the parent list can silently yield a different mode than intended. A similar situation can happen in `on-render` when parent and child both reassign `viewScope.summary`.

Safer designs:

- Each parent owns a distinct data group with clearly namespaced names.
- Never let two parents simultaneously "own" a writable variable without a contract.
- Policies determining modes should be centralized in **one service**.
- Test the final value of the variable, not only that the flow builds.

## 7. Collisions Between Parent Flows: Cases Requiring Proactive Design

### 7.1. Duplicate State IDs Across Two Parents

Parent A:

```xml
<view-state id="review">
    <transition on="back" to="enterDetails" />
</view-state>
```

Parent B:

```xml
<view-state id="review">
    <transition on="help" to="helpCenter" />
</view-state>
```

The child flow also has:

```xml
<view-state id="review" view="/WEB-INF/views/checkout/review.jsp">
    <transition on="confirm" to="saveOrder" />
</view-state>
```

When states share the same type and `id`, Web Flow attempts to merge them. The result can contain all three transitions `back`, `help`, and `confirm`, provided target states exist. If B's intent was a **completely different** `review` screen from A, this is not a scenario where you should expect "B overrides A."

### 7.2. Duplicate Transition Events

Both Parent A and B contribute to `review`:

```xml
<!-- A -->
<transition on="next" to="stepA" />
```

```xml
<!-- B -->
<transition on="next" to="stepB" />
```

The two transitions share the same key `on="next"` (and both leave `on-exception` undeclared). Rather than creating two distinct events, the algorithm attempts to **merge the corresponding transitions**. This easily causes confusion because both point to different targets.

**Do not treat parent ordering as a selector between `stepA` and `stepB`**, and do not rely on a "last writer wins" assumption like merging an ordinary map. Reliable approaches are:

1. Give each parent distinctly named events to prevent accidental collisions.
2. If the `next` event must mean different things per flow, let the child flow **own that transition directly**.
3. Inspect the built flow definition and test real events against your exact framework version.

### 7.3. Duplicate `on-start`, `on-render`, `on-exit` Hooks

These hooks **merge** rather than making the parent's hook disappear. If Parent A logs analytics in `on-render` and Parent B sends an email in `on-render`, the child flow could accidentally perform both whenever the screen re-renders. That is also a poor design example: `on-render` can run multiple times, so operations with side effects belong in transitions/action-states and business services.

If multiple parents need render actions, determine:

- Which actions read data, and which mutate state?
- Which actions depend on another action's output?
- Could scoped `result` variable names overwrite one another?
- Are side effects safe on re-render and across multiple browser tabs?

### 7.4. Duplicate `secured` Elements or Exception Handlers

`secured` is listed as mergeable by `attributes`, whereas `exception-handler` is non-mergeable. You must not treat a child flow's authorization rule as **erasing all rules inherited from parents**.

When branching on permissions or handling errors, test with authorized and unauthorized users, real exceptions, and handler ordering that can affect the outcome. For sensitive write operations, services must still enforce server-side authentication/authorization even when the flow declares `<secured>`.

## 8. Flow-Level and State-Level Inheritance Have Different Capabilities

Although the main topic is **multiple parent flows**, avoid confusing it with a similar-looking syntax on `view-state`:

```xml
<view-state id="editShipping"
            parent="common-form#editTemplate" />
```

Here, the string `common-form#editTemplate` consists of:

- `common-form`: ID of the flow owning the template state.
- `editTemplate`: ID of the template state inside that flow.
- `#` character: separator between the flow ID and state ID.

**State-level inheritance allows only one parent state**, and the child state must be of the **same type** as the parent state. For instance, a `view-state` cannot directly inherit from an `end-state`.

Comparison:

| Aspect | Flow-Level Inheritance | State-Level Inheritance |
| --- | --- | --- |
| Where declared | `<flow parent="A, B">` | `<view-state parent="A#template">` |
| Number of parents | **Multiple** flows | **One** state |
| Merge scope | Entire flow | Specified state |
| Parent reference | Flow ID | Flow ID + `#` + state ID |
| Typical meaning | Combining shared behaviors and states | Extending a specific state template |

Do not write:

```xml
<!-- Invalid under state-level inheritance rules -->
<view-state id="edit"
            parent="forms#baseEdit, security#securedEdit" />
```

If you need two sets of rules for the same state, consider extracting logic into services/validators, defining a single suitable parent template, or using flow-level inheritance while carefully controlling merge keys.

## 9. Flow Inheritance Differs from `FlowRegistry` Hierarchy

There is another attribute named `parent` at the **registry level**:

```xml
<webflow:flow-registry id="childRegistry"
                       parent="sharedRegistry">
    <webflow:flow-location
        path="/WEB-INF/flows/checkout/checkout.xml" />
</webflow:flow-registry>
```

Here, `parent="sharedRegistry"` **does not mean** every flow in `childRegistry` automatically inherits content from flows in `sharedRegistry`. It is a lookup relationship: when the child registry cannot find a flow ID, it asks the parent registry.

Meanwhile:

```xml
<flow parent="common-cancel, common-review">
```

is a request to **merge the definitions** of two specific flows. Both concepts can coexist in an application, yet they serve completely different purposes.

## 10. Resource Paths from Parent Flows Can Change Meaning

Per the official documentation, **external resource paths inside a parent flow should use absolute paths**. The reason: after merging, a relative path from the parent may be interpreted relative to the **child flow**.

Example layout:

```text
/WEB-INF/flows/
├── shared/
│   ├── common-review.xml
│   └── review.jsp
└── checkout/
    └── checkout.xml
```

If `common-review.xml` declares:

```xml
<view-state id="review" view="review.jsp" />
```

then after merging into `checkout.xml`, `review.jsp` may be looked up relative to `/WEB-INF/flows/checkout/`, **no longer matching the parent's location**. This is an easy bug to miss when XML files reside in different directories.

Safer declaration when referencing a view resource directly:

```xml
<view-state id="review"
            view="/WEB-INF/views/shared/review.jsp" />
```

If the application uses **Spring MVC logical view names**, configure an appropriate `ViewResolver`; then a name like `shared/review` resolves via its own naming convention rather than relative to the flow folder.

**Do not confuse user-facing URLs with resource paths**: `/WEB-INF/...` is a server-side webapp resource, typically not directly reachable by browsers.

## 11. Designing Multiple Parents Without Hidden Dependencies

A good parent flow should encapsulate **one clear concern** and document the contract for child flows to use.

| Parent Flow | Appropriate Responsibility | Contract to Document |
| --- | --- | --- |
| `common-cancel` | Global cancel event, `cancelled` end-state | Child flows accept cancellation and have no unexecuted mandatory save step |
| `common-review` | `review` state and Back transition | Child flow provides `enterDetails` state and appropriate view data |
| `common-errors` | Reusable error handlers | Provides message/error state; avoids routing to success on error |
| `common-security` | Shared state/transition protection rules | Security listener is registered; services enforce authorization |

### Practical Guidelines

1. **Name states and events intentionally.** Never reuse one ID for two different business meanings.
2. **Keep parents abstract when they are only templates.** Still register them in `FlowRegistry` for lookup.
3. **Never use `parent` order to resolve business conflicts.** When collisions happen, refactor or clarify contracts.
4. **Avoid actions with side effects in inherited hooks**, especially `on-render`.
5. **Avoid initialization-order dependencies between two parents.** If a strict sequence is required, service-level orchestration is easier to test.
6. **Prefer absolute resource paths in parents**, or logical view names backed by a matching resolver.
7. **Distinguish business reads/writes from flow definitions.** Inheritance reuses configuration; it does not replace transactions, validation, session handling, or service-layer authorization.
8. **Lock down and test merged behavior** before sharing a common flow across multiple modules, because modifying one parent affects all child flows.

### When Should You Avoid Multiple Parents?

If two parents repeatedly contend over the same `view-state id`, events, or scope variables, the model is tightly coupled. Consider one of these alternatives:

- Share Java services/actions and invoke them explicitly in child flows.
- Use `subflow-state` for genuinely independent sub-journeys.
- Use a single parent designed as a cohesive template.
- Keep flows separate if the cost of reasoning about merges outweighs reuse benefits.

The goal is not to maximize the number of parents, but to **reuse shared parts while keeping the resulting flow predictable**.

## 12. Test Matrix for Multiple Parent Flows

At a minimum, test both **definition structure** and **runtime execution behavior**:

| Scenario | How to Test | Expectation |
| --- | --- | --- |
| Missing parent registration | Configure `parent` referencing an ID absent from registry | Fails with a flow-building error rather than silently skipping the parent |
| Abstract parent | Attempt to launch `common-cancel` directly | Cannot run as a normal business flow |
| Multi-parent child | Load `checkout` flow | Contains valid states/transitions from both parents |
| Inherited `cancel` | Send `cancel` event at an appropriate view-state | Ends at `cancelled` without executing `saveOrder` |
| Duplicate state ID | Inspect/verify `review` after build | Only one `review`; has both Back and Confirm |
| Missing target state | Remove `enterDetails` in a test variant | Catches `back` transition lacking a valid target |
| Action order | Record A, B, CHILD in `on-start` | Observe order following action merge rules, not inferred from comma order |
| Swapping parents | Change to `parent="B,A"` in a dedicated test fixture | Uncovers any unexpected changes |
| Two parents sharing an event | Create fixture intentionally duplicating `on="next"` | Verify merge result and target state match contract |
| Resource paths | Render view located in a parent directory distinct from child's | Path does not resolve incorrectly |
| Security rule | Send privileged event as unauthorized user | Server blocks it, not merely hiding a button |
| Exception handler | Force service to throw expected exception | Follows recovery path, does not report success |
| Multi-child regression | Modify a shared parent | All affected child flows still pass navigation tests |

### How to Think About Order Testing

An integration flow test can use a bean that records events in sequence:

```java
public class TraceService {
    private final java.util.List<String> events =
            new java.util.ArrayList<>();

    public void record(String name) {
        events.add(name);
    }

    public java.util.List<String> snapshot() {
        return java.util.List.copyOf(events);
    }
}
```

This is an **illustrative test helper**, not a concurrency-safe singleton bean. In real tests, use a fresh instance per test or a context-isolated thread-safe collector, then launch the flow and inspect `snapshot()`.

With `parent="A, B"` and the `on-start` example in section 6, the expected assertion is:

```text
["B", "A", "CHILD"]
```

If you only test the initial state without observing merged hooks, ordering bugs can stay hidden. Whenever a parent flow changes, testing affected child flows is an effective regression safeguard.

### Do Not Infer Everything from Raw XML Alone

To verify the outcome, inspect the **flow definition built** by the registry/framework or run the corresponding navigation tests. Reading three separate XML files only shows the inputs; the merge rules determine the final contents.

In STEP 4, test examples serve as learning material; running tests, deep QA, and real integration verification belong to subsequent development/testing steps.

## 13. Common Mistakes and Fixes

### Mistake 1: Confusing Multiple Parents with Sequential Execution Order

**Misconception:** `parent="A, B"` means the user passes through A and then B before entering the child.

**Reality:** Web Flow merges **definitions** A and B into the child. A flow execution runs the states/transitions of the **final merged definition**.

### Mistake 2: Using Parent B to Completely Override Parent A

**Misconception:** Putting B after A deletes every state or action from A whenever they share an ID.

**Reality:** Mergeable elements with matching keys are **merged**, while non-mergeable actions can coexist. If you want to replace a behavior completely, redesign the contract/flow instead of expecting override.

### Mistake 3: Assuming Listing A First Means A's `on-start` Runs First

**Misconception:** `parent="A, B"` order works like a Java call list.

**Reality:** The algorithm merges parents from left to right, yet parent actions can be **prepended**. Observe execution order, test set variables, and avoid hidden cross-dependencies.

### Mistake 4: Parent and Child States Share an ID but Differ in Type

For example, a parent defines `end-state id="review"` while the child defines `view-state id="review"`. This is not a same-type `view-state` pair whose contents can merge. Duplicate state IDs or incompatible configurations can cause flow-building failures. Use distinct IDs and design outcomes/states clearly.

### Mistake 5: Relative Parent Resources

**Symptom:** Child flow cannot find `review.jsp` even though the file sits next to the parent flow.

**Cause:** Relative paths after merging may be resolved relative to the child flow's directory.

**Fix:** Use absolute resource paths or logical view names aligned with your resolver.

### Mistake 6: Parent Flow Transitions to a Nonexistent State

**Symptom:** Global `cancel` transition or template `review` state points to a target state missing in the child.

**Fix:** Document mandatory state IDs; ensure the final definition contains valid targets; add tests for all inherited events.

### Mistake 7: Neglecting Security Because `secured` Was Inherited

**Symptom:** A state has a security rule in XML, yet a data-writing action service still trusts form input or stale permissions.

**Fix:** Register the security listener properly and re-check authorization/resource ownership inside the service transaction.

### Mistake 8: Modifying One Parent Breaks Many Child Flows

**Symptom:** Adding a transition or action to a common flow alters the behavior of multiple unrelated journeys.

**Fix:** Treat common flows like a shared API; maintain contracts and regression tests for child consumers; modify shared elements through proper review.

## 14. Self-Practice Exercise

Given three flows:

```xml
<!-- Parent A -->
<flow xmlns="http://www.springframework.org/schema/webflow"
      abstract="true">
    <on-start>
        <evaluate expression="trace.record('A')" />
    </on-start>
    <end-state id="aborted" />
</flow>
```

```xml
<!-- Parent B -->
<flow xmlns="http://www.springframework.org/schema/webflow"
      abstract="true">
    <on-start>
        <evaluate expression="trace.record('B')" />
    </on-start>
    <view-state id="review">
        <transition on="back" to="edit" />
    </view-state>
</flow>
```

```xml
<!-- Child -->
<flow xmlns="http://www.springframework.org/schema/webflow"
      parent="A, B">
    <on-start>
        <evaluate expression="trace.record('CHILD')" />
    </on-start>
    <view-state id="edit">
        <transition on="next" to="review" />
    </view-state>
    <view-state id="review">
        <transition on="confirm" to="done" />
    </view-state>
    <end-state id="done" />
</flow>
```

**Answer the following:**

1. Which flow is merged first? What does the intermediate result M1 contain?
2. After merging B, how many distinct transition events does the `review` state have?
3. Under the action-prepending example, what is the order of `trace.record(...)` calls?
4. Why is `review` still not a child flow execution?
5. If a relative view `review.jsp` sits next to flow B, is it still guaranteed to resolve properly when the child flow is in another directory?
6. If reversed to `parent="B, A"`, what must be retested?
7. If B has `transition on="confirm" to="approve"` and the child already has `on="confirm" to="done"`, why should you not assume two independent transitions exist?

**Guided answers:** (1) M0 merges with A first, then B; (2) `back` and `confirm`, i.e. two events; (3) `B, A, CHILD` per the action-prepending rule; (4) states are merged into the child flow definition; (5) no—use an absolute resource or an appropriate view resolver; (6) action ordering, merged contents, permissions, and navigation; (7) transitions with the same key are merged rather than selected via "later flow completely overwrites earlier."

## 15. Summary

**Multiple parent flows** are a powerful feature for reusing Spring Web Flow configuration:

- Use `parent="A, B, C"` **at the `<flow>` level** to declare multiple parent flows.
- Web Flow merges **sequentially from left to right**: Child → Child+A → (Child+A)+B → ...
- Elements of the **same type and key** are merged; elements with distinct keys are added. **There is no full override** like what people commonly expect from Java classes.
- **Most** new elements from a parent are appended at the end; however, actions like `evaluate`, `set`, and `render` from a parent are **prepended**, so action execution order can differ from the `parent` string order.
- Parents must **be registered**; use `abstract="true"` if a parent is not an independently runnable flow.
- `parent` on a **state** accepts only a single `flowId#stateId`; `parent` on a **FlowRegistry** is a lookup relationship, not a definition merge.
- Relative resources inside a parent easily break after merging; use absolute paths or logical view names backed by a resolver.
- Always test the **post-merge definition**, events, security, errors, and regressions across all child flows sharing the parents.

### References

- [Spring Web Flow 3.0.2 Reference Guide — Flow Inheritance](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#flow-inheritance): multiple parents, flow-level/state-level inheritance, abstract flows.
- [Spring Web Flow 3.0.2 Reference Guide — Inheritance Algorithm](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#inheritance-algorithm): mergeable/non-mergeable elements and the action-prepending rule.
- [Spring Web Flow 3.0.1 API — `AbstractModel`](https://docs.spring.io/spring-webflow/docs/3.0.1/api/org/springframework/webflow/engine/model/AbstractModel.html): list merge methods and `addAtEnd`.
- [Spring Web Flow 3.0.2 Reference Guide — `FlowRegistry` options](https://docs.spring.io/spring-webflow/docs/3.0.x/reference/#flow-registry-options): flow registration, IDs, and distinguishing parent registries.
