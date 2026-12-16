# Re-rendering and Reconciling New Descriptions with the Current UI

In declarative UIs, developers describe the desired interface based on state and props. When data changes, the program produces a new UI description. The framework compares the new description against the structure created previously, determines which parts need to be added, updated, moved, or removed, and applies those changes to the displayed UI.

This process is commonly called **reconciliation**. It serves as the bridge between the declarative description and the actual UI: the developer specifies what the UI should look like in the current state, and the framework decides how to update the component tree and UI nodes to match that description.

Understanding reconciliation explains why a render pass does not mean rebuilding the entire DOM, why **keys** matter in lists, why components can preserve or lose state when structure changes, and why side effects should not run directly inside a render function.

## 1. Declarative UI Starts from State

In the declarative approach, the UI is a result of state and props:

\[
UI = render(state, props)
\]

This is a conceptual model. The render function takes current data and returns a description of the UI structure. When state changes, the framework invokes the render process again to obtain a new description.

A counter example:

~~~jsx
function Counter() {
  const [count, setCount] = useState(0);

  return (
    <section>
      <p>Current value: {count}</p>
      <button onClick={() => setCount(count + 1)}>
        Increment
      </button>
    </section>
  );
}
~~~

When the user clicks the button, `count` state is updated. The next render describes a paragraph with the new value. The developer does not have to manually locate the text node and call an API to replace its content; the framework handles the difference between the previous and next descriptions.

This contrasts with direct DOM manipulation:

~~~javascript
let count = 0;
const label = document.querySelector('#count');

document.querySelector('#increment').addEventListener('click', () => {
  count += 1;
  label.textContent = String(count);
});
~~~

In the imperative example, code specifies which node to find and which property to modify. In the declarative example, code describes the UI for each state value; the framework manages the update process.

Both approaches can produce the same visual interface. The difference lies in where responsibility for tracking state and computing updates resides.

## 2. Rendering Creates a New Description, Not Necessarily Immediate UI Changes

In many frameworks, rendering is the step of computing the UI description. It does not necessarily write to the DOM at the exact moment the component function executes.

A high-level cycle:

~~~text
State / props change
        |
        v
Framework schedules update
        |
        v
Render: produce new UI description
        |
        v
Reconciliation: compare old tree and new tree
        |
        v
Commit: apply necessary changes
        |
        v
UI is updated
~~~

Frameworks organize internals differently. Some use a virtual DOM and a tree-diffing algorithm; some track dependencies or signals to know which UI regions need recalculation; others maintain separate element/render trees. Yet the shared idea remains separating UI computation from applying changes to the display platform.

### Render and Commit Are Two Distinct Phases

The **render phase** determines which components need recalculation and generates the new description. The framework may defer, batch, or re-run this computation depending on update scheduling and concurrency mechanisms.

The **commit phase** applies the identified changes to the DOM, native views, or target UI platform. Operations such as updating node attributes, mounting new nodes, unmounting old nodes, and synchronizing certain refs typically belong to this phase.

Because render may be invoked multiple times or discarded before commit, side effects like calling APIs, writing data, or registering event listeners should not be placed directly inside the render body. Operations that must synchronize with the UI lifecycle belong in the appropriate effect/lifecycle mechanism.

### UI Descriptions Are Not Always a Virtual DOM

Virtual DOM is a common implementation technique: the framework creates an object tree describing nodes, compares the new tree with the previous tree, and produces update operations. However, "declarative UI" is broader than Virtual DOM. Frameworks may use compilers, dependency tracking, retained trees, or signal-based updates.

Thus, reconciliation is the concept of aligning the UI structure with a new description; Virtual DOM is merely one technique for doing so.

## 3. Comparing the Old Tree and the New Tree

Suppose the previous render produced this description:

~~~jsx
<section>
  <h1>Order</h1>
  <p>Status: Processing</p>
</section>
~~~

After state changes, the new description is:

~~~jsx
<section>
  <h1>Order</h1>
  <p>Status: Delivered</p>
</section>
~~~

The framework observes that the overall structure has not changed. Only the text content of the `p` paragraph differs from before. An implementation using a virtual DOM can generate a single update operation for the corresponding text node rather than tearing down the entire section and rebuilding it from scratch.

We can visualize the comparison:

| Position | Old description | New description | Change |
|---|---|---|---|
| Root | section | section | Keep node |
| Child 1 | h1: Order | h1: Order | Unchanged |
| Child 2 | p: Processing | p: Delivered | Update text |

Reconciliation typically needs to answer:

- Is the new node the same type as the old node?
- Do the two nodes share the same identity?
- Which props or attributes changed?
- Which children are kept, added, removed, or moved?
- Which components need to re-render?
- Which components' state and lifecycle should be preserved or reinitialized?

The output is a set of changes to commit. Algorithmic details depend on the framework and are not necessarily a general-purpose diff between two arbitrary trees.

In a virtual DOM model, the framework typically compares the new description against the stored description tree from the previous render. It does not necessarily re-read the entire live DOM and compare every node against a newly constructed one. Retaining prior information lets the framework track component identity, state, and node relationships. If an external library arbitrarily modifies DOM managed by the framework, the two models can diverge; use integration APIs or explicitly delegated DOM regions.

## 4. Identity Determines Which Components Are Preserved

The framework needs to know whether a new node is a continuation of an old node or a different node altogether. When identity is recognized accurately, the framework can preserve internal state, DOM nodes, focus, and certain platform states. When identity changes, the component may be unmounted and recreated.

In many component-based frameworks, identity usually depends on:

- Position in the component tree.
- Element/component type.
- Key, if provided.
- Framework-specific identity rules.

Example:

~~~jsx
function App({ showDetails }) {
  return (
    <main>
      {showDetails
        ? <DetailsPanel />
        : <SummaryPanel />}
    </main>
  );
}
~~~

When `showDetails` flips from `false` to `true`, the component at that position changes from `SummaryPanel` to `DetailsPanel`. The framework generally treats this as a different component: internal state from `SummaryPanel` does not carry over to `DetailsPanel`.

If the same component type with the same identity remains at that position, state is typically preserved across renders.

### The Same Component Type Can Preserve State

~~~jsx
function Profile({ user }) {
  return <ProfileForm user={user} />;
}
~~~

When the `user` prop switches from one user to another while `ProfileForm` stays at the same position with the same identity, the form's internal state may be preserved. If the form holds `draftName` state, the old draft value can linger.

That may be desirable if the form represents one continuous session, or it may be a bug if each user requires an independent form session. When business identity changes, express it with a `key` or reset state explicitly according to clear rules.

## 5. Keys in Lists: Matching Old Items with New Items

Lists are where reconciliation most easily confuses identity. Consider a list of users:

~~~jsx
users.map(user => (
  <UserRow user={user} />
))
~~~

If the list order changes, the framework needs to know which row corresponds to which user. Relying solely on position can treat the item at index 0 before and after as the same component even though they represent two different people.

Attach a stable key derived from data identity:

~~~jsx
users.map(user => (
  <UserRow key={user.id} user={user} />
))
~~~

Keys help the framework match old items to new items via a stable identifier. When the list is reordered, the framework can preserve the component corresponding to each user and update its position.

### Example: Prepending an Item to a List

Old list:

~~~text
Index 0 -> Alice
Index 1 -> Binh
Index 2 -> Chi
~~~

New list:

~~~text
Index 0 -> An
Index 1 -> Alice
Index 2 -> Binh
Index 3 -> Chi
~~~

If keys are indices, the framework may pair:

| Old key | Old item | New key | New item |
|---|---|---|---|
| 0 | Alice | 0 | An |
| 1 | Binh | 1 | Alice |
| 2 | Chi | 2 | Binh |

Existing components get paired with different data by position, causing internal state such as typed input, expanded state, or selection to shift onto the wrong row.

If keys are stable IDs:

| Key | Item |
|---|---|
| user-1 | Alice |
| user-2 | Binh |
| user-3 | Chi |

When An is prepended with its own ID, the existing keys remain unchanged. The framework recognizes the three existing users as the same old components, only relocated.

### Avoid Random Keys

If a new key is generated on every render:

~~~jsx
items.map(item => (
  <Row key={Math.random()} item={item} />
))
~~~

the framework treats every item as brand new on each render. Old components are torn down and new ones created. Internal state, focus, or in-progress input may be lost, while node creation overhead increases.

### When Can Index Keys Be Acceptable?

Index keys can suffice if a list is truly static: its order never changes, items are never inserted or removed in the middle, and items hold no internal state tied to identity. Whenever items can be added, removed, sorted, or filtered, use a stable key from the data.

Keys must be unique among sibling elements, not necessarily globally unique across the entire application. Keys are also hints for reconciliation, not business props automatically passed into child components in every framework.

## 6. Adding, Removing, Moving, and Replacing Nodes

When the new description differs from the old one, reconciliation can produce several kinds of changes:

| Change in description | High-level action |
|---|---|
| New node present | Mount/insert node |
| Old node absent | Unmount/remove node |
| Same identity, props changed | Keep node and update necessary parts |
| Item moved while key stays the same | Move or reorder node per framework mechanism |
| Type or key changed | Usually creates a new identity, removes old node, and mounts new node |
| Child switches from present to absent | Unmount the corresponding subtree |

Conditional rendering example:

~~~jsx
function StatusMessage({ error }) {
  return (
    <div>
      {error
        ? <p className='error'>Unable to load data</p>
        : <p className='success'>Data loaded</p>}
    </div>
  );
}
~~~

When `error` changes, the `p` node may be updated or replaced depending on identity and description structure. If both branches use the same element type in the same position, the framework may keep the element and update its props/text; if the type or key differs, the component may be recreated.

Do not rely on internal optimization details to store business state. State should live in a component or store with an appropriate identity, rather than depending on whether the framework happens to reuse a node.

## 7. State Updates Do Not Equal One DOM Update per Call

A single event can trigger multiple state updates. The framework may batch updates to avoid redundant consecutive renders/commits.

Example:

~~~jsx
function Example() {
  const [count, setCount] = useState(0);
  const [label, setLabel] = useState('Initial');

  function handleClick() {
    setCount(count + 1);
    setLabel('Clicked');
  }

  return (
    <button onClick={handleClick}>
      {label}: {count}
    </button>
  );
}
~~~

The framework can combine both state updates into a single render/commit pass. Therefore, do not assume every `setState` call triggers an independent UI update.

If the new value depends on the previous state value, functional updates are clearer and safer:

~~~jsx
setCount(previous => previous + 1);
setCount(previous => previous + 1);
~~~

In a framework with an update queue, both updater functions are applied sequentially to the prior state, resulting in an increment of two. By contrast, closure-based calls:

~~~jsx
setCount(count + 1);
setCount(count + 1);
~~~

may request the same new value twice if both read the same `count` snapshot. Batching and scheduling details vary across frameworks; follow the state-update contract of the framework in use.

### State Is a Snapshot for One Render

In function component models like React, the state variables seen by the render function belong to that specific render. Calling a setter asks the framework to update state and re-render; it does not mutate the current local variable immediately.

~~~jsx
function Counter() {
  const [count, setCount] = useState(0);

  function handleClick() {
    setCount(count + 1);
    console.log(count);
  }

  return <button onClick={handleClick}>{count}</button>;
}
~~~

In this handler, the log reads the `count` snapshot from the render that created the handler, not the newly requested value. Understanding snapshots prevents reading state immediately after a setter and assuming the UI or local variable has changed instantaneously.

## 8. Why Should Rendering Be Pure and Repeatable?

The framework may call render multiple times to compute, verify, process concurrent updates, or discard an uncommitted render result. Therefore, render should be a pure computation of state and props:

~~~jsx
function Greeting({ name }) {
  return <h1>Hello, {name}</h1>;
}
~~~

Given the same inputs, render should yield an equivalent description without mutating external systems.

An unsuitable example:

~~~jsx
function BadComponent({ orderId }) {
  fetch('/api/orders/' + orderId);
  document.title = 'Orders';
  return <h1>Orders</h1>;
}
~~~

If render is invoked multiple times, requests may be sent repeatedly and `document.title` altered mid-computation. A discarded render must leave no side effects behind.

Tasks such as calling APIs, subscribing, starting timers, or synchronizing with external systems belong in event handlers or appropriate effects/lifecycles. Choose the location based on what triggers the work:

- User-initiated actions, such as submitting a form, belong in event handlers.
- Synchronizing with an external system based on state/props, such as subscribing to a channel, belongs in effects/lifecycles.
- Computing values derivable from props/state should happen during render or via selectors/memoization, without a separate effect if no side effect is involved.

## 9. Effects and Cleanup After UI Commit

Effects allow a component to synchronize with external systems after the UI has been committed. For example, a component subscribing to chat room status:

~~~jsx
function ChatRoom({ roomId }) {
  useEffect(() => {
    const connection = connectToRoom(roomId);
    connection.open();

    return () => {
      connection.close();
    };
  }, [roomId]);

  return <p>Room: {roomId}</p>;
}
~~~

When `roomId` changes, the framework runs the previous effect's cleanup and then executes the new effect per the framework's contract. When the component unmounts, cleanup releases subscriptions or resources.

Effects are not the default place to compute derived data. For instance:

~~~jsx
const fullName = firstName + ' ' + lastName;
~~~

should generally be computed directly during render instead of copied into state and synced with an effect. Keeping multiple copies of the same data in separate states lets them diverge.

### Dependencies Must Reflect the Data Used by the Effect

If an effect reads `roomId` without declaring it properly in dependencies, the effect may continue using a stale value. Conversely, dependencies that change constantly can cause the effect to clean up and re-run too frequently.

When designing an effect, determine:

- Which external system is being synchronized?
- Which values does the effect need?
- When must subscriptions be canceled or replaced?
- Is cleanup safe if executed multiple times?
- If an older request finishes after a newer one, how do we prevent writing stale data?

UI reconciliation and external system synchronization are related but distinct. The UI framework reconciles the UI description; effects/controllers synchronize side effects with external systems.

## 10. Optimization: Re-rendering Does Not Always Update the DOM

A component may re-render yet produce an unchanged description. The framework can recognize that no mutations are needed and skip writing to the DOM for that part.

Example:

~~~jsx
function ProductCard({ product }) {
  return (
    <article>
      <h2>{product.name}</h2>
      <p>{product.price}</p>
    </article>
  );
}
~~~

If `ProductCard` re-renders with the same `name` and `price`, the framework may not need to update text nodes. However, the render pass and comparison themselves still incur cost.

### Render Cost and Commit Cost

Two types of cost should be distinguished:

- **Render cost:** executing component functions, computing data, creating node descriptions, and reconciling.
- **Commit cost:** applying mutations to the DOM/native UI, syncing layout/paint, or updating platform views.

A UI can render frequently yet commit little; it can also render rarely yet commit heavy changes such as measuring layout, creating many nodes, or triggering platform work.

### Memoization

Memoization caches computation results or skips rendering when inputs do not change under a comparison rule.

~~~jsx
const visibleProducts = useMemo(
  () => products.filter(product => product.active),
  [products]
);
~~~

Here the list is filtered again only when the `products` reference changes per the framework's dependency rules. Memoization is useful when computations are expensive or when stable identity benefits child components.

Avoid adding memoization everywhere. It carries cache storage cost, dependency comparison overhead, and extra code complexity. Measure before optimizing.

### Structural Sharing and Immutable Updates

When state is an object or array, produce new values instead of mutating the old object directly:

~~~jsx
setUser(previous => ({
  ...previous,
  displayName: 'An'
}));
~~~

A new reference helps the framework and memoization utilities detect which slice of state changed. Structural sharing preserves references to unchanged branches so the entire structure does not need rebuilding.

If mutated in place:

~~~javascript
user.displayName = 'An';
setUser(user);
~~~

the object reference may remain identical. Identity-based comparison checks may miss the change, or memoized children may fail to update as expected. Exact rules depend on the framework, yet immutable updates typically yield a more predictable contract.

## 11. Reconciliation Does Not Replace Good State Design

If state is modeled redundantly, the UI easily enters contradictory states. For example, storing both `products` and `visibleProducts` in state:

~~~jsx
const [products, setProducts] = useState([]);
const [visibleProducts, setVisibleProducts] = useState([]);
~~~

Every time `products` or the filter changes, the application must synchronize both states. If a branch forgets to update `visibleProducts`, the UI shows stale data.

If `visibleProducts` is simply the filtered result of `products` and the filter, derive it:

~~~jsx
const visibleProducts = products.filter(matchesFilter);
~~~

Store independent state only when it genuinely has its own lifecycle. A lean state model makes rendering deterministic and reconciliation predictable.

### Where Should State Live?

State should live in a component or store with an appropriate ownership scope:

- State used by a single component: local state.
- State shared among sibling components: lifted to their common parent.
- State used broadly across an application area: appropriate context or store.
- State originating from a server: managed with dedicated cache, loading status, and synchronization APIs.

Do not lift every state into a global store. The broader the state's scope, the more parts of the UI a change can trigger to recompute.

## 12. Stateful Inputs and Preserving Focus

An input can be controlled by state:

~~~jsx
function SearchBox() {
  const [query, setQuery] = useState('');

  return (
    <input
      value={query}
      onChange={event => setQuery(event.target.value)}
    />
  );
}
~~~

`query` state is the source of the input's value. When the user types, an event updates state; the new render describes the input value; commit syncs the value to the DOM.

If reconciliation continuously replaces the input with a new node due to random keys or changing component types, focus and cursor position can be lost. If the input preserves its identity, the framework can typically preserve the DOM node and interaction state much better.

### Controlled and Uncontrolled

- Controlled inputs pull their value from application state; changes flow through events and state updates.
- Uncontrolled inputs let the DOM hold the current value; the application reads it when needed via a ref or form submission.

Choose the model based on requirements. Controlled suits instant validation, synchronization with state, or driving UI from the value. Uncontrolled can be simpler for forms needing little per-keystroke synchronization.

Reconciliation respects input identity; however, preserving selection/caret also depends on the update type and how the framework syncs DOM attributes.

## 13. Reconciliation and Other Update Models

Declarative UI is not a single implementation model. Several approaches exist:

| Model | Update mechanism | Strengths | Things to watch |
|---|---|---|---|
| Imperative DOM | Code calls APIs directly to modify nodes/attributes | Fine control over individual operations | Author manages state and synchronization manually |
| Virtual DOM reconciliation | Builds new description tree, diffs against prior tree | State-driven UI description, optimized mutations | Diffing and component identity carry overhead |
| Fine-grained reactivity | Tracks dependencies, updates exact dependent regions | Can avoid re-rendering large trees | Requires understanding dependencies and tracking |
| Retained-mode UI tree | Retains element tree and updates nodes from state | Integrates platform layout/paint and lifecycles | Identity and lifecycle rules vary by framework |

Models can be combined. A framework may use a compiler to generate dependency tracking, a retained tree to hold nodes, and a reconciliation step for certain structures.

What declarative UIs share is describing UI from data, with the runtime managing the update process.

## 14. Common Mistakes from Misunderstanding Reconciliation

### Thinking Every Render Rebuilds the Entire DOM

Rendering usually creates a new description. The framework reconciles and commits only necessary changes per its algorithm. Rebuilding the entire DOM is not the default meaning of declarative rendering.

### Thinking If a Component Does Not Render, the DOM Cannot Change

Some updates can originate from parent components, the framework, the browser, or external systems. Moreover, render and commit are separate phases; measure and observe in the right place.

### Using Index or Random Values as Keys

Indices can skew identity when lists insert, delete, or sort. Random keys cause components to be treated as brand new on every render. Use stable keys tied to data.

### Placing Side Effects Inside Render

Render may run repeatedly or fail to commit. Side effects in render easily repeat and create out-of-sync external UI states.

### Storing Derived Data as Separate State

Multiple copies of data requiring synchronization increase the risk of contradictory state. Derive data whenever it can be computed directly from existing state.

### Using Memoization to Fix Every Problem

Memoization does not substitute for a clean state model, stable keys, or efficient algorithms. Identify actual costs before adding caching.

## 15. Testing Reconciliation and UI Behavior

UI testing should focus on user-observable behavior while verifying key identity and lifecycle scenarios.

### Core Scenario Suite

| Scenario | What to verify |
|---|---|
| State changes a text value | UI displays the updated content |
| State does not change | No unnecessary mutations occur if guaranteed by framework |
| Component with same identity re-renders | Internal state is preserved per contract |
| Component type or key changes | Old state resets when a new identity is created |
| List prepends an item | Existing item state stays bound to its key |
| List reorders | Content, focus, and state follow item identity |
| Item is removed | Corresponding component unmounts and cleanup runs |
| Effect dependencies change | Old cleanup and new setup execute properly |
| Input updates | Value, focus, and caret behave properly |
| Render runs multiple times | No repeated side effects occur from render |

### Testing Across Layers

- **Unit tests:** verify render/selector functions or view-model creation logic.
- **Component tests:** render components, dispatch events, and assert content/attributes.
- **Integration tests:** test multiple components with state stores, routing, and data loading.
- **End-to-end tests:** verify user interactions, focus, keyboard handling, navigation, and browser behavior.
- **Performance profiling:** measure render duration, commit duration, rendered component counts, and significant layout/paint operations.

Avoid testing by coupling deeply to Virtual DOM internals. Prefer testing UI and behavior against public contracts; use profilers or framework tools for performance diagnostics.

## 16. Workflow for Analyzing a UI Update

When a UI fails to update as expected or renders excessively, check in sequence:

1. Which state or props changed?
2. Is the new value genuinely different under the framework's comparison rules?
3. Which components were scheduled to render?
4. How does the new description differ from the old one in nodes, types, props, or children?
5. Are keys and component identities stable?
6. Did the framework commit any mutations?
7. Which effects re-ran because dependencies changed?
8. Is there duplicated derived state synced incorrectly?
9. Are there side effects in render or duplicate event-handler registrations?
10. Does the profiler show cost in render, commit, layout, or external work?

This workflow separates state bugs, identity bugs, reconciliation bugs, and side-effect bugs instead of blindly adding memoization or forcing re-renders.

## Conclusion

In declarative UI, state and props produce a new UI description. Reconciliation compares that description against the existing structure to determine which nodes/components are kept, updated, added, moved, or removed; commit applies changes to the actual UI. Identity and keys let the framework match old items to new items, especially in lists. Rendering should be pure because it may re-run or not commit; side effects belong in event handlers or appropriate effects/lifecycles. When state is modeled cleanly, keys are stable, and the render/reconcile/commit phases are well understood, UIs become easier to predict, test, and optimize.
