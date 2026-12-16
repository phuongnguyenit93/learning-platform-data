# Comparing Declarative UI Models Without Framework Lock-In

Declarative UI is not a single syntax or framework. It is a way of structuring programs where the author describes UI structure, state, and presentation rules, while a runtime, compiler, or UI system takes responsibility for synchronizing that description with the actual screen. Platforms may use virtual UI trees, reactive dependency graphs, compiled templates, immutable widgets, or layout constraint systems. They differ in how they detect changes and update the interface, yet all aim to separate display intent from sequences of per-node mutation commands.

To compare these models without tying yourself to framework names, separate three layers: the **description model** (what the author declares), the **update model** (how the system determines what needs recalculating), and the **rendering model** (how changes reach the DOM, native views, canvas, or render surface). Two frameworks with similar syntax may run on very different runtimes; conversely, two frameworks with different syntax may share the same data-driven principles.

## 1. What Declarative UIs Share

A UI typically depends on input data, local state, shared state, and the display environment. This can be modeled conceptually as:

\[
UIDescription = View(State, Props, Environment)
\]

Where:

- `State` is data that changes over time and affects the UI.
- `Props` are inputs supplied by a parent component or an external system.
- `Environment` holds context such as theme, locale, screen size, permissions, or configuration.
- `View(...)` describes the UI structure and attributes required for those inputs.

When the user interacts, the program receives an event and updates state or dispatches a business request. The UI system then recomputes the needed description, determines differences, and applies changes to the display platform.

```text
User events / external data
                 |
                 v
        Update state or model
                 |
                 v
       Compute UI description from data
                 |
                 v
       Detect parts needing updates
                 |
                 v
      Commit to display platform
                 |
                 v
         User sees updated UI
```

The common thread is not that every system uses a virtual DOM or re-renders an entire tree. What they share is deriving the UI from declared state and rules while the system handles updating mechanics.

## 2. Separating Description, Update, and Rendering Models

These three dimensions are frequently conflated when comparing frameworks:

| Layer | Question | Examples |
|---|---|---|
| Description model | What does the author use to declare UI structure and relationships? | Component tree, template, widget tree, binding expressions |
| Update model | How does the system know what data changed and what to recompute? | Virtual-tree diff, dependency tracking, compiler-generated updates, change detection |
| Rendering model | Where are final changes applied? | DOM, native views, render objects, canvas, or GPU surface |

For instance, a component tree can be processed via a virtual DOM or via a compiler generating direct updates. Thus, "component-based" describes how the UI description is organized, whereas "fine-grained reactive" describes how dependencies are tracked. They are not mutually exclusive labels: a system can use a component tree for code organization and a reactive graph for granular updates inside components.

## 3. Component Tree Model: Dividing UI into Contracted Parts

A component tree models the UI as nested parts. Each component receives inputs, may own local state, and composes child components.

```text
Application
└── ProductPage
    ├── ProductHeader
    ├── ProductGallery
    ├── ProductDetails
    │   ├── Price
    │   └── Availability
    └── AddToCartButton
```

This model organizes the UI by responsibility. `ProductDetails` does not need to know how the whole page loads data; it simply receives a product and describes name, price, and availability. The parent decides what data flows down and which actions flow up.

A component can be understood as a description function:

```text
ProductDetails(product, locale) -> UI description
```

A component tree is an organizational and composition model. It does not dictate whether the runtime re-renders the entire tree, tracks individual fields, or targets native views. Different update strategies can operate beneath the same component structure.

## 4. Virtual-Tree Reconciliation: Compute New Description, Then Diff

A widespread strategy re-evaluates components or a subtree to produce a new description, then compares it against the prior description. The system identifies which nodes or attributes changed and commits updates to the real UI.

Conceptual example:

```text
Previous state: quantity = 1
Previous view:  Text("Quantity: 1")

Next state:     quantity = 2
Next view:      Text("Quantity: 2")

Reconciliation:
  keep Text structure
  update content from "Quantity: 1" to "Quantity: 2"
```

This model offers an important advantage: components declare desired output, while the framework handles diffing and synchronization. Authors do not have to remember what text an old node currently displays.

### Characteristics

- Straightforward to organize UIs into components and nested trees.
- Components can be re-evaluated when state or props change.
- Runtime uses node-matching rules, node type, position, and keys to keep, create, move, or remove elements.
- Computing a new description does not imply recreating every DOM node; reconciliation can retain matching nodes and commit only required diffs.

### Trade-offs

If render scope is overly broad or trees grow large, creating and comparing descriptions can carry cost. Unstable keys prevent the system from recognizing element identity in lists. Optimization typically relies on component boundaries, memoization, state placement, and profiling.

A virtual tree is one update strategy, not the sole definition of declarative UI. Several frameworks omit a virtual DOM entirely while still declaring UI from state.

## 5. Fine-Grained Reactivity: Tracking the Dependency Graph

Another model tracks dependencies between data values and the UI fragments consuming them. When a value changes, the system marks or re-executes only direct dependents.

For example, a screen with three regions:

```text
price ───────> PriceLabel
quantity ────> QuantityInput
price ──┐
        ├────> TotalLabel
quantity┘
```

If `quantity` changes, `QuantityInput` and `TotalLabel` update. `PriceLabel` does not depend on `quantity`, so it does not recompute just because quantity changed.

A hypothetical reactive API might express this as:

```javascript
const price = signal(120_000);
const quantity = signal(2);
const total = computed(() => price.value * quantity.value);

effect(() => {
  totalLabel.textContent = formatMoney(total.value);
});
```

`signal`, `computed`, and `effect` here are illustrative names demonstrating the model, not tied to a specific library API. `total` depends on `price` and `quantity`; whenever either changes, the expression recomputes and the effect synchronizes the total label.

### Characteristics

- Tracks dependencies at value or expression granularity.
- Can update narrow regions without re-evaluating a large surrounding component.
- Derived values are computed from source signals.
- Runtime typically manages the dependency graph, execution order, and feedback-loop prevention.

### Trade-offs

When dependencies are tracked automatically, update flows can become harder to see if code builds dynamic dependencies or effects perform multiple side effects. An effect that writes back to a value it also reads can trigger loops. Subscription cleanup and disappearing dependencies require clear rules.

Fine-grained reactivity describes how the system knows what needs updating. It can pair with component trees rather than replacing component composition.

## 6. Compiled Templates: Static Analysis at Build Time

Some models lean heavily on a compiler. Templates are analyzed at build time; the compiler identifies static nodes, dynamic expressions, and dependencies, then emits targeted update code.

Conceptual template:

```html
<section>
  <h2>Shopping Cart</h2>
  <p>Hello, {{ customerName }}</p>
  <p>Total: {{ total }}</p>
</section>
```

The compiler recognizes `<section>` and `<h2>` as static structure, while the two expressions need updating only when their corresponding data changes. At runtime, the system need not reconstruct a full description tree every time; it executes generated instructions targeting those text nodes directly.

### Characteristics

- Analyzes structure and dependencies before runtime.
- Generates specialized update code for dynamic bindings.
- Reduces runtime overhead by shifting decisions to build time.
- Can catch certain template errors earlier.

### Trade-offs

Build pipelines are more complex, and some errors surface only at runtime with real data. Highly dynamic templates or structural shifts can limit static optimization. The compiler must preserve exact semantics when emitting code; faulty build-time optimizations produce hard-to-trace bugs.

Compiled templates are an implementation strategy. A compiler-driven framework may still employ component trees, reactive dependency graphs, or both.

## 7. Widget Trees and Render Trees: Layered Object Descriptions

On non-DOM platforms, interfaces may be described using widget or view trees. A widget is often an immutable description of structure and properties; the framework maintains separate runtime objects managing identity, layout, interaction, and painting.

The layers can be pictured as:

```text
Application state
       |
       v
Widget / View description
       |
       v
Element / retained runtime tree
       |
       v
Layout and render objects
       |
       v
Native surface / GPU / screen
```

Exact class names vary by platform. What matters is that description trees can be recreated cheaply while matching runtime objects remain retained based on identity and structure. When state changes, the framework reconciles the new description with existing runtime elements, updates necessary properties, and runs layout and repaint on affected regions.

Widget trees make UI structure and composition readable. However, do not conflate widgets, elements, and render objects; they carry distinct lifecycles and responsibilities. Widgets may act purely as immutable configuration, while elements or render objects retain runtime state.

## 8. Data Binding: Relationship Between Model and View

Data binding describes how values in a model appear in the UI and how user interactions flow back to the model.

### One-Way Binding

Unidirectional flow typically moves from state/model to view:

```text
Model / State ───────> View
       ^                  |
       |                  |
       +---- Event -------+
```

User interactions generate events; handlers or actions update the model. The view receives new state and synchronizes. Unidirectional flow clarifies the source of truth and makes tracing easier when multiple components display the same value.

### Two-Way Binding

Bidirectional binding lets view edits update the model while model edits update the view:

```text
Model <──────────────> View
```

For example, an input's value binds to `searchText`; typing updates the model, and external model updates refresh the input.

Two-way binding is convenient for simple forms, yet it can obscure where data changes if multiple components bind to the same model. You must track which event altered a value, where validation executes, and how nearly simultaneous updates resolve.

Two-way binding is not inherently non-declarative. It remains a declarative way to state view-model synchronization, provided update contracts are clear and do not create competing sources of truth.

## 9. Constraint-Based Layout: Declaring Geometric Relationships

Beyond content, element positions and sizes can be described via constraints. Rather than assigning fixed coordinates to each element, authors declare relationships such as:

- The button's leading edge equals the form's leading edge.
- The text field's width matches the content area's width.
- Two buttons sit on the same row with a minimum gap.
- Content can shrink down to a readable minimum width.
- Images preserve aspect ratio while fitting within their container.

Conceptual constraints:

```text
form.leading = parent.leading + 16
form.trailing = parent.trailing - 16
submitButton.top = emailField.bottom + 12
submitButton.width >= 120
submitButton.centerX = form.centerX
```

A layout engine solves these constraints to compute actual frames based on screen size, content, fonts, and bounds. This is declarative because the author states required geometric relations while the engine solves coordinates.

Constraint-based layout combines cleanly with component trees or templates. It solves layout geometry rather than replacing state and event models. A UI may use a component tree for content hierarchy, reactive state for data updates, and a constraint solver for positioning.

## 10. State Ownership: Who Decides the Value?

Different UI models share one principle: every piece of state needs a clear authoritative source.

Common categories of state:

- **Local state:** needed by only one component or UI region, such as menu open/closed state.
- **Shared state:** read or updated by multiple components, such as a shopping cart.
- **Derived state:** computed from other state, such as totals or filtered row counts.
- **Server state:** data owned by an external service, such as an orders list.
- **URL state:** state that should be shareable or restorable via links, such as filters and current page.
- **Form draft:** user-edited data not yet committed to the system.

If a value lives simultaneously inside a component, a store, and the URL without a synchronization rule, those copies can drift. Designate one primary source and specify how projections stay updated.

For example, product filters can live in the URL as a shareable source. Components read query parameters to build filter state; changing a filter updates the URL. Product data queries follow that filter, while whether the filter drawer is expanded can stay local state.

## 11. Event Flow and State Updates

Declarative UIs still handle interactions. The difference is that events typically express intent or actions, and state updates follow explicit rules.

```text
Click "Add to cart"
        |
        v
Dispatch(AddItem(productId))
        |
        v
State transition / reducer / store action
        |
        v
New cart state
        |
        v
View description is recalculated
```

The action/reducer model is one way to structure updates, not a mandatory requirement of every framework. It helps when state has many transitions or requires history logging. For small local state, direct setters may suffice.

A clean transition can be expressed as:

\[
State_{next} = reduce(State_{current}, Action)
\]

A reducer defines how state evolves per action. Separating transitions from views allows testing business rules without rendering UI.

## 12. Lifecycles and Side Effects Complement UI Descriptions

UI descriptions often need to interact with external systems such as networks, timers, media, observers, or native APIs. Declarative systems provide hooks, effects, lifecycle callbacks, or subscriptions to synchronize these resources.

A general lifecycle:

1. Component or view description is built from state/props.
2. The system attaches it to the runtime tree and display platform.
3. External resources are initialized when needed.
4. When dependencies change, old resources clean up and new resources initialize.
5. When the component is removed, subscriptions, listeners, or connections are released.

Not every framework executes effects at the same moment. Some split render and commit; some rely on lifecycle hooks; some automate subscription tracking. Read the specific contract to know when DOM/native views are accessible and when cleanup occurs.

An enduring principle is avoiding uncontrolled side effects while computing UI descriptions. Render or computed expressions should be as pure as possible; external interactions require bounded lifecycles and cleanup.

## 13. Identity and Keys: Keeping State Attached to the Right Element

When lists change, the runtime must match new elements to prior elements. Relying solely on position causes additions, deletions, or reorders to bind internal state to the wrong objects.

List before:

```text
[A, B, C]
```

After removing A:

```text
[B, C]
```

If identity relies only on index, slot 0 may be treated as the same instance even though the item changed from A to B. Stable keys or equivalent identifiers let the runtime keep state, focus, and resources bound to the right item.

Identity matters beyond lists. It governs component replacements, navigation, animations, form inputs, and native resources. Keys must stay stable within the scope the runtime uses for matching; generating random keys on every render destroys element tracking.

## 14. Update Models Do Not Decide Business Policy

A framework can synchronize the UI, yet it does not automatically decide application rules. For example, when the user clicks "Save", the UI may show a loading state. The application must still decide:

- Should input be validated before sending?
- Are concurrent submissions allowed?
- When a request fails, is the draft preserved?
- If the server returns normalized data, which state updates?
- If the user navigates away mid-save, is the request canceled?

These decisions belong to state transitions, business logic, and asynchronous workflow management. Never confuse the framework rendering properly with the application enforcing business policies properly.

An explicit state model might look like:

```text
FormState =
    Editing(draft)
  | Submitting(draft, requestId)
  | Saved(serverValue)
  | Failed(draft, error)
```

This model clarifies which data persists during submission, which states permit editing, and where errors lead. It can be expressed using union types, state machines, or equivalent framework constructs.

## 15. SSR, Hydration, and Cross-Platform UIs

Some declarative models can generate initial UI on a server (server-side rendering, SSR), send HTML to the browser, and attach interactivity on the client. Hydration connects the client-side runtime tree to the pre-rendered markup.

This requires initial server and client renders to match compatibly. If either depends on current time, random numbers, unsynchronized data, or environment differences, markup can mismatch and cause hydration warnings or re-renders.

On mobile or desktop, UI descriptions can translate into native views or render surfaces instead of the DOM. A declarative component does not necessarily correspond to an HTML node. What matters is that the framework maintains a clear mapping from description to target platform and manages runtime object lifecycles and identity.

SSR/hydration and native rendering are implementation capabilities of specific systems. They do not alter the principle that UI descriptions derive from state and stay synchronized with the display surface.

## 16. Comparing Models Across Common Criteria

| Model | Primary unit of description | Change detection | Typical update scope | Key considerations |
|---|---|---|---|---|
| Component tree | Components and parent-child hierarchy | Component props/state change | Affected component or subtree | Component boundaries, state ownership |
| Virtual-tree reconciliation | UI description tree | Builds new tree and diffs against previous | Differing nodes per diff rules | Render cost, identity, keys |
| Fine-grained reactivity | Signals, computed values, dependencies | Tracks reads/writes or dependency graph | Directly dependent expressions/nodes | Effect loops, cleanup, dynamic dependencies |
| Compiled template | Templates and bindings | Compiler generates update code for dynamic expressions | Bindings marked dirty | Build complexity, dynamic structure, source maps |
| Widget/render tree | Widget or view descriptions | Reconciles description with runtime objects | Matching element/render objects | Identity, layout, native lifecycles |
| Constraint-based layout | Geometric relations and bounds | Constraints or input dimensions change | Dependent layout subregions | Conflicting constraints, priorities, solver cost |
| Data binding | Model-view relationships | Model or view emits changes | Linked bindings | One-way/two-way, source of truth, feedback loops |

Rows in this table are not strictly mutually exclusive. One system may use a component tree for code organization, compiled templates for code generation, fine-grained reactivity for dependency detection, and constraint layout for positioning. The table separates dimensions rather than listing isolated frameworks.

## 17. Expressing the Same Requirement Across Models

Suppose a screen displays total price from `price` and `quantity`.

### Component Description

```text
CartSummary(price, quantity):
    render Text("Total: " + price * quantity)
```

The component takes two inputs and returns a text description.

### Reactive Dependency Description

```text
total = computed(price * quantity)
Text binds to total
```

`Text` depends on the computed value; whenever `price` or `quantity` changes, `total` recalculates.

### Template Description

```html
<span>Total: {{ price * quantity }}</span>
```

The compiler/runtime recognizes the dynamic expression and updates the corresponding text.

### Widget Description

```text
TextWidget(value = formatMoney(price * quantity))
```

The widget describes the text property. The framework reconciles the new widget against existing runtime elements.

All four express the same data-to-UI relationship, yet carry different runtime costs and lifecycles. You cannot judge which is superior from syntax brevity alone.

## 18. Trade-Offs in Performance and Predictability

When selecting or evaluating a model, consider both computation cost and display-platform update cost:

- **Description cost:** how often must components re-render, templates execute, or computed expressions re-evaluate?
- **Dependency granularity:** does the runtime know precisely which regions depend on a changed value?
- **Diff/commit cost:** does comparing and patching nodes outweigh recomputing?
- **Memory overhead:** how many trees, dependency graphs, or runtime objects stay retained?
- **Scheduling:** how are updates batched, prioritized, or deferred?
- **Layout/paint:** do updates trigger wide layout recalculations, rasterization, or repaints?
- **Debuggability:** can you trace which state change caused a UI region to update?

Fine-grained updates are not universally faster. Dependency tracking carries bookkeeping overhead and can grow complex when graphs mutate dynamically. Virtual-tree diffing can perform well on small trees with stable structure. Compilers cut runtime work at the cost of build complexity. Widget trees cleanly separate configuration from render objects yet still pay layout and paint costs.

Performance evaluations must reflect real workloads: tree size, update frequency, binding count, layout complexity, target hardware, and user interaction patterns.

## 19. Trade-Offs in Architecture and Developer Experience

Beyond raw speed, models differ in comprehensibility and control:

| Criterion | Questions to ask |
|---|---|
| Readability | Can readers easily discern UI structure and data sources? |
| State ownership | Is it clear who owns and may mutate each piece of state? |
| Predictability | Do identical state/props yield identical UI descriptions? |
| Debugging | Can you trace the chain event → state → view? |
| Interop | Can DOM, native, or canvas libraries integrate cleanly? |
| Lifecycle | When are resources created and cleaned up? |
| Testing | Can logic be tested independently of the renderer? |
| Platform reach | Does the same model target web, mobile, and desktop? |
| Tooling | How strong are compiler diagnostics, inspectors, profilers, and accessibility tooling? |

A highly flexible model can make data flow harder to trace. A convention-heavy model promotes consistency yet demands learning framework lifecycles and state patterns. Evaluate against application requirements and team strengths, not demo syntax alone.

## 20. Testing Declarative UI Models

Testing should be layered by responsibility:

1. **State transitions:** identical state and actions produce the expected new state per rules.
2. **Derived values:** computed values or selectors return accurate results when dependencies change.
3. **View descriptions:** input data produces the expected component/template/widget structure.
4. **Binding:** model changes reflect in the view; when two-way binding is used, view edits update the model accurately.
5. **Identity:** inserting, deleting, and reordering lists never misbind state or focus to the wrong item.
6. **Lifecycles/effects:** subscriptions, timers, listeners, and connections clean up when dependencies change or components unmount.
7. **Layout:** constraints do not conflict and the UI works across representative screen sizes.
8. **Integration:** actual behavior on DOM/native renderers satisfies user workflows and accessibility.

Avoid asserting on render counts or created node counts unless those are part of the system's public contract. Tests should verify observable behavior and outputs, while benchmarks measure performance details.

## 21. Choosing an Appropriate Model

Key considerations:

- When interfaces have clear component structure and teams value composition and ecosystem support, component trees provide an accessible organizational foundation.
- When many UI regions depend directly on granular values needing targeted updates, fine-grained reactivity fits well.
- When templates are largely static and build-time optimization pays off, compiled templates reduce runtime work.
- When platforms require native widgets or render surfaces, widget/render trees fit better than DOM assumptions.
- When layout demands intricate geometric relationships and fluid sizing, constraint-based layout addresses the exact problem.
- When forms need straightforward model-view synchronization, data binding cuts boilerplate; for complex shared state, define authoritative ownership explicitly.

In practice, teams rarely pick just one model in isolation. An application may use a component tree for structure, state machines for transitions, reactive stores for shared data, compiled templates for views, and a constraint engine for layout.

## 22. Questions for Reading Any UI System Framework-Agnostically

When approaching an unfamiliar system, ask:

1. Are UI descriptions organized with components, templates, widgets, or something else?
2. Where are state and props owned? What is the source of truth for each datum?
3. Does the runtime detect changes via re-rendering, dependency tracking, compiler-generated updates, or another mechanism?
4. What is the smallest update unit: component, binding, node, or render object?
5. How is element identity preserved—keys, object identity, or another mechanism?
6. Do model and view synchronize one-way or two-way?
7. Is layout described using flow, flex, grid, or constraints?
8. Through which lifecycle are side effects and external resources managed?
9. Can state transitions and view descriptions be tested without booting the renderer?
10. What tooling exposes dependencies, renders, layout, and accessibility?

Comparing declarative UI models framework-agnostically clarifies which ideas are universal principles and which are implementation strategies. Component trees, reactive graphs, compiled templates, widget trees, data binding, and constraint layouts address distinct aspects of describing and maintaining interfaces. By separating the description model, update model, and rendering model, you can learn new frameworks faster, evaluate trade-offs more accurately, and pick architectures matched to your data, target platforms, and operational needs.
