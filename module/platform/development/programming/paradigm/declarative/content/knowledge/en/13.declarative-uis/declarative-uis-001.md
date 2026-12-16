# Describing UI Trees from Application Data and State

In imperative UIs, code typically describes each direct operation on the screen: creating an element, attaching it to a parent node, changing its content, hiding a region, or removing a row. When a UI has many states, multiple display branches, and continuously changing data, this approach tends to scatter update operations and makes it hard to keep the screen consistent.

Declarative UIs express the opposite: **given the current data and state, what structure and content should the UI have**. The application describes the component tree, display conditions, lists, and attributes; the framework or UI engine is responsible for creating, updating, and removing visible elements when data changes.

A concise way to picture this is:

\[
UI = render(data, state, props)
\]

This expression does not mean every framework uses the same rendering algorithm. It expresses the principle that the UI is the result of interpreting data, state, and component inputs. When state changes, the system recomputes the relevant description and updates the UI to reflect the new state.

## 1. From DOM Operations to Describing the Result

Suppose you need to display a user's name and login status.

With direct DOM manipulation, code might find elements and change their content:

```javascript
const title = document.querySelector("#welcome");
const loginButton = document.querySelector("#login-button");

if (user) {
  title.textContent = `Hello, ${user.name}`;
  loginButton.hidden = true;
} else {
  title.textContent = "You are not logged in";
  loginButton.hidden = false;
}
```

As the application gains more states, the author must remember to update every affected element across all branches. Missing a single operation can leave the screen in an inconsistent state, such as a heading saying the user is logged in while the login button is still visible.

With the declarative approach, we describe the result based on state:

```jsx
function Welcome({ user }) {
  return (
    <section>
      <h1>{user ? `Hello, ${user.name}` : "You are not logged in"}</h1>
      {!user && <button>Log in</button>}
    </section>
  );
}
```

When `user` has a value, the component describes a welcome heading and does not create a login button. When `user` is `null`, it describes a default heading and the login button. The framework decides which UI nodes need to change so that the screen output matches the new description.

This example uses JSX and React for illustration. Vue templates, Svelte, Angular templates, SwiftUI, Jetpack Compose, and other UI DSLs have their own syntax but share the same idea of describing UI from data and state.

## 2. What Is a UI Tree?

A UI typically has a hierarchical structure. A page may consist of a navigation bar, a main content area, and a footer; the main content area may contain a heading, filters, a list, and pagination. This structure can be described as a tree:

```mermaid
flowchart TD
    A[App] --> B[Header]
    A --> C[Main]
    A --> D[Footer]
    C --> E[FilterPanel]
    C --> F[ProductList]
    F --> G[ProductItem]
    F --> H[ProductItem]
    F --> I[ProductItem]
```

Each node in the tree represents a component, a primitive UI element, or a content region. Parent-child relationships express how components are nested. This tree is the logical model of the UI; the framework can translate it into the DOM, native views, canvas commands, or another output form.

JSX example:

```jsx
function ProductPage({ products }) {
  return (
    <PageLayout>
      <Header />
      <main>
        <FilterPanel />
        <ProductList products={products} />
      </main>
      <Footer />
    </PageLayout>
  );
}
```

`ProductPage` does not need step-by-step instructions to create `Header`, append it to `main`, and then attach `Footer`. It describes component relationships. The framework interprets this structure and manages the lifecycle of the UI nodes.

### 2.1. Component Tree and DOM Tree Are Not Identical

A component tree is the component structure at the application level. A DOM tree is the node structure the browser uses to represent the document. A component may produce multiple DOM elements, a single DOM element, or no elements at all depending on conditions.

For example, `ProductList` is one component, yet it may produce a `ul` with many `li` elements. A component used purely for computation or logic organization may return its children without creating its own DOM wrapper.

Therefore, when speaking of a "UI tree", you should distinguish whether you mean the framework's description tree or the final element tree rendered by the platform. The two trees are related, but they do not necessarily have the same number of nodes or the same structure.

## 3. Data, Props, and State

Three sources of information usually determine the UI: data, props, and state.

- **Data** is the business information presented by the UI, such as a list of products, a user profile, or search results.
- **Props** are inputs that a parent component passes to a child component. Props describe what the component should display or which context it operates in.
- **State** is information that changes with interaction or the application lifecycle, such as the selected filter, the open tab, form input content, or data-loading status.

Example:

```jsx
function ProductCard({ product, selected }) {
  return (
    <article data-selected={selected}>
      <h2>{product.name}</h2>
      <p>{product.price.toLocaleString("vi-VN")} đ</p>
    </article>
  );
}
```

`product` and `selected` are props. The component receives inputs and describes the corresponding content. It does not mutate props to change the parent component; if state needs to change, the component emits an event or invokes a callback passed down by the parent.

State is typically held in a component or a state management store. When state changes, the UI engine schedules a recomputation of the affected UI description. Not all data should become state: values that can be derived from existing props or state should generally be computed rather than stored separately.

## 4. UI Is a Function of State

A core principle of declarative UI is that the same logical inputs produce the same UI description, provided the render function does not depend on side effects or external mutable sources.

```jsx
function CartSummary({ items }) {
  const itemCount = items.reduce((sum, item) => sum + item.quantity, 0);
  const total = items.reduce(
    (sum, item) => sum + item.quantity * item.unitPrice,
    0
  );

  return (
    <section>
      <p>{itemCount} items</p>
      <strong>{total.toLocaleString("vi-VN")} đ</strong>
    </section>
  );
}
```

Quantity and total price are calculated from `items`. If `items` changes, the next render produces the corresponding updated content. There is no need to store `itemCount` and `total` separately in state if they can always be computed from cart data.

### 4.1. State Is the Source of Truth for the UI

If a piece of state is stored in multiple places and updated independently, the copies can drift out of sync. For example, storing `items`, `itemCount`, and `total` in three separate state variables requires every add/remove/edit operation to update all three in lockstep.

It is usually better to store the minimal base data and compute *derived values* during rendering or via selectors. This reduces the number of invariants you must maintain and prevents contradictory states.

### 4.2. Rendering Should Be Pure and Predictable

A good render function focuses on describing the UI. It should not send HTTP requests, write to a database, mutate global variables, or manipulate the DOM directly during rendering. Those actions are side effects and belong in event handlers, effects, or appropriate service layers.

If rendering both computes the UI and alters external data, the framework may invoke render multiple times for checks, optimizations, or concurrent updates; side effects could repeat and make results unpredictable.

## 5. Conditional Rendering: Describing the UI by Condition

A UI often has branches such as loading, error, empty data, or loaded results. We describe the appropriate branch based on the current state.

```jsx
function UserPanel({ status, user, error }) {
  if (status === "loading") {
    return <Spinner label="Loading profile" />;
  }

  if (status === "error") {
    return <ErrorMessage message={error.message} />;
  }

  if (!user) {
    return <EmptyState message="No profile yet" />;
  }

  return <UserProfile user={user} />;
}
```

Each state produces a different tree description. The framework adds, updates, or unmounts the corresponding components. This style makes the states supported by the UI explicit.

### 5.1. Boolean Conditions and Display Expressions

For a small region, conditional expressions can be used:

```jsx
{isAdmin && <AdminTools />}
{hasError ? <ErrorMessage /> : <Content />}
```

Conditions must have clear types and semantics. In JavaScript, the expression `0 && <Panel />` evaluates to `0`, which can accidentally render the number 0 instead of rendering nothing. If a condition can be a number, convert it to an explicit Boolean:

```jsx
{items.length > 0 && <ItemList items={items} />}
```

With multiple mutually exclusive states, using `if`, `switch`, or a dedicated status component is usually easier to read than deeply nested expressions.

## 6. Rendering Lists from Data

A list of data can be mapped into a list of components or UI elements:

```jsx
function ProductList({ products }) {
  return (
    <ul>
      {products.map(product => (
        <li key={product.id}>
          <ProductCard product={product} />
        </li>
      ))}
    </ul>
  );
}
```

Each data item produces a subtree in the UI tree. When data items are added, removed, or reordered, the framework needs to identify which data item corresponds to which component.

### 6.1. Why Are Stable Keys Needed?

In React, `key` helps reconciliation identify each list item across renders. Keys should be stable and unique among sibling elements in the list.

```jsx
// Prefer a stable identifier from the data
products.map(product => (
  <ProductCard key={product.id} product={product} />
));
```

Avoid defaulting to the array index as a key if the list can have items inserted, deleted, or reordered:

```jsx
// Can mismatch component state when the order changes
products.map((product, index) => (
  <ProductCard key={index} product={product} />
));
```

If a row is removed from the middle, subsequent indices shift. The framework may treat the component at that position as the same old component and mistakenly preserve internal state, such as draft input text or expanded state. A stable key binds state to the right data entity.

A key is not a display attribute automatically received as a prop by the child component. If the component needs `product.id`, pass it explicitly as a separate prop.

### 6.2. Empty Lists and Duplicate Data

Define how the UI looks when the list is empty:

```jsx
function ProductResults({ products }) {
  if (products.length === 0) {
    return <EmptyState message="No products found" />;
  }

  return <ProductList products={products} />;
}
```

If the data can contain two items with the same ID, keys are no longer unique. This usually signals an issue in the source data or data-merging logic. Do not generate random keys on every render to hide the error; doing so forces the framework to treat every component as new and destroys state preservation.

## 7. Component Composition: Splitting the Tree with Clear Responsibilities

Components split the UI into reusable and testable units. A component should have clear responsibilities, understandable inputs, and bounded side effects.

Order management page example:

```jsx
function OrdersPage({ orders, filters, onFilterChange }) {
  const visibleOrders = orders.filter(order => {
    return filters.status === "ALL" || order.status === filters.status;
  });

  return (
    <PageLayout>
      <PageHeader title="Orders" />
      <OrderFilters value={filters} onChange={onFilterChange} />
      <OrderList orders={visibleOrders} />
    </PageLayout>
  );
}
```

`OrdersPage` coordinates data and structure. `OrderFilters` describes the filters; `OrderList` describes the list; `PageHeader` describes the header. Component structure clarifies responsibility boundaries and allows each region to evolve independently.

### 7.1. Props Down, Events Up

A common pattern is unidirectional data flow:

```mermaid
flowchart TD
    A[Parent state] -->|props| B[Child component]
    B --> C[User interaction]
    C -->|callback / event| A
    A --> D[New state]
    D --> B
```

The parent component owns the state and passes values down to children via props. When the user interacts, the child calls a callback to notify its intent. The parent updates state, and the UI re-renders with the new props.

Unidirectional flow makes tracing the cause of changes easier. A child component does not silently mutate parent data; it emits meaningful events such as `onStatusChange`, `onDelete`, or `onSubmit`.

### 7.2. Choosing Where State Lives

State should live in the lowest common component capable of serving all components that need it. If two sibling components both need a filter, state can be lifted to their common parent. If many independent, distant regions need the same state, context or a state store can be used.

Do not place every piece of state into a global store. State serving only a single input or accordion can stay inside that component. Choosing the right scope reduces re-render reach and avoids unnecessary coupling.

## 8. Events Changing State and Updating the UI

Declarative UIs do not eliminate events. They separate describing the visual result from handling interactions.

Counter example:

```jsx
function Counter() {
  const [count, setCount] = useState(0);

  return (
    <section>
      <p>Clicked {count} times</p>
      <button onClick={() => setCount(value => value + 1)}>
        Increment
      </button>
    </section>
  );
}
```

The button's callback describes the state update action. When state changes, the framework re-runs rendering to produce a new description. The author does not need to look up the `p` element and manually mutate `textContent`.

### 8.1. State Is Immutable from Render's Perspective

In React, objects and arrays should be updated by creating new values rather than mutating existing state values directly:

```jsx
setItems(current =>
  current.map(item =>
    item.id === changed.id ? { ...item, done: true } : item
  )
);
```

Creating new values lets the framework and comparison utilities detect changes according to state conventions. Mutating an old object in place can break change detection or cause other components to observe unexpected mutations.

### 8.2. Updating State Does Not Mean Immediate DOM Mutation

Frameworks typically schedule updates and may batch multiple changes to reduce renders. Therefore, do not assume calling `setState` updates the DOM immediately on the next line. If you need to perform an action after the UI has updated, use the framework's appropriate mechanism rather than reading the DOM right after the update call.

## 9. Asynchronous Data and UI State

A screen fetching data from an API often has multiple states: idle (not started), loading, success with empty results, success with data, and failure.

This can be modeled with an explicit state:

```jsx
const [request, setRequest] = useState({
  status: "idle",
  data: [],
  error: null
});
```

The UI interprets the state:

```jsx
function Results({ request }) {
  switch (request.status) {
    case "loading":
      return <Spinner />;
    case "error":
      return <ErrorMessage message={request.error.message} />;
    case "success":
      return request.data.length > 0
        ? <ResultList items={request.data} />
        : <EmptyState message="No results" />;
    default:
      return <p>Enter criteria to search</p>;
  }
}
```

This model avoids using multiple independent Booleans such as `isLoading`, `hasError`, `isSuccess`, and `isEmpty`, which could accidentally be true at the same time in an invalid state. A state machine or discriminated union keeps states clearly mutually exclusive.

### 9.1. Loading Is Not Empty Data

`data: []` can represent a valid result with zero records, or it can be the initial value before a request finishes. Looking only at the list, the UI cannot distinguish "not loaded yet" from "loaded with no results". Request status must be modeled separately.

### 9.2. Preventing Stale Results from Overwriting Newer Results

A user may issue two queries in quick succession. If the first request finishes after the second, the stale result can overwrite the newer data. Use request cancellation, a request ID, or a version check so that only results belonging to the active query are accepted.

This is an asynchronous data synchronization problem that conditional rendering alone cannot solve. Declarative UI helps display states clearly; data logic must still ensure results match the right request.

## 10. Controlled Inputs and Forms

An input can be controlled by state. The displayed value always reflects state; when the user types, the event handler updates state.

```jsx
function SearchBox() {
  const [query, setQuery] = useState("");

  return (
    <label>
      Search
      <input
        value={query}
        onChange={event => setQuery(event.target.value)}
      />
    </label>
  );
}
```

This is a controlled input. State is the source of truth for the input's value. The application can normalize, validate, or use that value to compute UI output.

Uncontrolled inputs let the browser or widget retain the internal value, which the application reads when needed via a ref or form submission. Both approaches have their uses; choose based on requirements for instant validation, state synchronization, and form integration.

### 10.1. Validation as Part of State

A form can represent states such as `pristine`, `dirty`, `valid`, `invalid`, `submitting`, `submitted`, or `failed`. Error messages and submit button states are derived from state:

```jsx
<button disabled={!formValid || submitting}>
  {submitting ? "Submitting..." : "Submit"}
</button>
```

Do not just change an input's border color via separate DOM manipulation. Represent errors in state and describe attributes, messages, and accessibility states from that data.

## 11. Side Effects: Separating External Actions from Rendering

A UI may need to call APIs, register subscriptions, set timers, or synchronize with an external library. These are *side effects*, because they interact with the outside world rather than just computing a UI description.

In React, `useEffect` is a mechanism for synchronizing a component with an external system:

```jsx
function UserDetails({ userId }) {
  const [user, setUser] = useState(null);

  useEffect(() => {
    const controller = new AbortController();

    fetch(`/api/users/${userId}`, { signal: controller.signal })
      .then(response => {
        if (!response.ok) throw new Error("Failed to load profile");
        return response.json();
      })
      .then(setUser)
      .catch(error => {
        if (error.name !== "AbortError") {
          // Update error state in a real application
        }
      });

    return () => controller.abort();
  }, [userId]);

  return user ? <UserProfile user={user} /> : <Spinner />;
}
```

The example shows the effect running when `userId` changes and cleanup aborting the previous request when the effect is no longer relevant. Real applications typically use a request-state object to represent loading, success, and error states completely.

Not every framework uses an effect hook. Some frameworks have lifecycles, resources, loaders, or reactive effects of their own. The general principle is separating pure UI description from synchronization with APIs, timers, browser APIs, or external services.

### 11.1. Effects Are Not for Computing Every Derived Value

If `fullName` is simply `firstName + lastName`, you do not need an effect to update `fullName` into state whenever one part changes. Compute it directly during render or via a selector. Effects are suited for external synchronization, not duplicating internal data that can be derived.

### 11.2. Cleanup and Lifecycle

When a component unmounts or dependencies change, an effect may need to cancel old subscriptions, timers, or requests. Cleanup prevents callbacks from updating stale state and avoids resource leaks.

## 12. Reconciliation: Turning a New Description into UI Changes

When state or props change, the framework must determine which parts of the UI need updating. The process of comparing the previous and new description trees is commonly called reconciliation.

A high-level model:

```mermaid
flowchart TD
    A[State or props change] --> B[Create new UI description]
    B --> C[Compare against previous description]
    C --> D[Identify components/elements to update]
    D --> E[Apply changes to display platform]
    E --> F[User sees updated UI]
```

In React, this process generally involves rendering and reconciling the element tree. Other frameworks may use a compiler, fine-grained reactivity, or other update mechanisms; not every declarative UI builds a Virtual DOM.

What a component author needs to care about is the output contract: given the same data and state, what UI does the component describe. The framework can optimize how changes are applied as long as observable behavior conforms to the contract.

### 12.1. Identity, Key, and Position in the Tree

The framework must determine which components persist across a new render. In React, identity is influenced by position in the tree, component type, and `key`. If the component type or key changes, internal state may be reinitialized because the framework treats it as a different component.

This is why you should not define a new component function inside a parent component on every render if doing so changes identity unintentionally. You must also choose stable keys when lists change.

### 12.2. Do Not Equate Reconciliation with Virtual DOM

Virtual DOM is a technique of representing an intermediate element tree used by some frameworks. Reconciliation is the process of determining differences and updating the result. Compiler-driven frameworks can compile templates into direct update instructions without rebuilding an entire Virtual DOM tree.

Thus, "declarative UI" is an intent-level programming model; Virtual DOM is only one of several implementation techniques.

## 13. Accessibility Must Also Be Described by State

A declarative component must describe not only visible content, but also semantics for assistive technologies. For example, a button submitting a form should reflect a disabled or busy state; error messages must be associated with their corresponding input fields; open menus must convey their expanded state.

```jsx
function SaveButton({ saving, onSave }) {
  return (
    <button
      type="button"
      disabled={saving}
      aria-busy={saving}
      onClick={onSave}
    >
      {saving ? "Saving..." : "Save changes"}
    </button>
  );
}
```

The `saving` state simultaneously controls content, interactivity, and accessibility attributes. Changing only the text without updating `disabled` or appropriate ARIA attributes can mislead users of assistive technologies.

Principles to maintain:

- Use appropriate semantic HTML elements such as `button`, `label`, `nav`, `main`, and `form`.
- Associate labels with input fields.
- Express errors and statuses through both text content and appropriate attributes.
- Maintain sensible focus order when opening/closing dialogs or menus.
- Do not rely on color alone as a signal.
- Ensure `disabled`, `expanded`, `selected`, and `busy` states reflect true state.

## 14. Testing Declarative UIs

Because components describe results from inputs, you can test them across combinations of props and state. A pure component is generally easy to test because it does not require booting the entire application or calling external services.

Common test layers:

1. **Render test:** given specific props/state, do the expected content and structure appear?
2. **Conditional test:** do loading, empty, error, and success render the right branches?
3. **List test:** do adding, removing, and reordering data produce the right rows and identities?
4. **Interaction test:** do clicks, typing, and submissions trigger callbacks or update state properly?
5. **Accessibility test:** are labels, roles, accessible names, and ARIA states accurate?
6. **Async test:** how are loading, results, errors, aborted requests, and out-of-order responses handled?
7. **Integration test:** do components coordinate properly with the router, store, API, and forms?

Example with React Testing Library:

```jsx
test("shows a login action when there is no user", () => {
  render(<Welcome user={null} />);

  expect(screen.getByRole("heading", { name: "You are not logged in" }))
    .toBeInTheDocument();
  expect(screen.getByRole("button", { name: "Log in" }))
    .toBeInTheDocument();
});
```

Tests verify the UI through user-observable semantics rather than relying heavily on class names or internal structure that may change.

### 14.1. Testing State Transitions

Do not test individual states in isolation only. Test transitions such as:

- idle → loading → success.
- idle → loading → error → retry → success.
- Has data → filtered to empty → clear filter → has data.
- Form pristine → dirty → invalid → valid → submitting → submitted.
- Dialog closed → open → closed.

Many UI bugs appear during state transitions, such as a spinner failing to disappear after an error, stale errors persisting after re-entering input, or focus failing to return to the trigger button when a dialog closes.

## 15. Performance and Render Scope

Declaring a UI does not guarantee optimal updates from the framework without proper design. When data is large or the component tree is complex, render scope and derived computations can affect performance.

Several principles:

- Place state at the smallest scope sufficient to satisfy sharing needs.
- Split components along clear responsibilities and data boundaries.
- Use stable keys so the framework accurately tracks element identity.
- Avoid repeating expensive computations when they can be safely cached.
- Use memoization only when justified by measurement or clear dependencies.
- Paginate, virtualize, or lazy-load large lists.
- Avoid creating unnecessary new objects/functions if they defeat memoization in child components.
- Measure using a profiler and near-realistic data scales.

Memoization does not replace a good data model. If state is placed too high and every component depends on a large object that is recreated constantly, wide regions may re-render. Narrow state scope and clarify data flow first; only then optimize with memoization or selectors.

## 16. Composite Example: Order List Screen

Suppose a screen needs to display an order list, a status filter, and the count of matching orders. The component can receive `orders` from the data layer, hold the filter in state, and derive the visible list:

```jsx
function OrdersScreen({ orders }) {
  const [status, setStatus] = useState("ALL");

  const visibleOrders = orders.filter(order =>
    status === "ALL" || order.status === status
  );

  return (
    <main>
      <h1>Orders</h1>

      <label>
        Status
        <select value={status} onChange={event => setStatus(event.target.value)}>
          <option value="ALL">All</option>
          <option value="PENDING">Pending</option>
          <option value="PAID">Paid</option>
          <option value="CANCELLED">Cancelled</option>
        </select>
      </label>

      <p>{visibleOrders.length} orders</p>

      {visibleOrders.length === 0 ? (
        <p>No matching orders.</p>
      ) : (
        <ul>
          {visibleOrders.map(order => (
            <li key={order.id}>
              <OrderRow order={order} />
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
```

In this example:

- `orders` is the input data.
- `status` is state owned by the screen.
- `visibleOrders` is derived data computed from `orders` and `status`.
- `select` is a controlled input whose displayed value reflects state.
- The empty condition determines the UI branch.
- `map` turns each order into a child branch.
- `key={order.id}` keeps row identity stable as the list changes.

When the user chooses a different status, only `status` state changes. The next render recomputes `visibleOrders` and describes the new list. You do not need to write imperative commands removing old `li` elements and manually creating new ones.

## 17. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Declarative UIs have no event handlers | Event handlers are still needed to express interaction intent and update state |
| Frameworks always build a Virtual DOM | Virtual DOM is just one strategy; other frameworks use compilers or fine-grained reactivity |
| Every render recreates the entire DOM | Frameworks typically reconcile and apply only necessary changes according to their mechanisms |
| You can store every display value in state | Derivable values should be computed from base data to avoid state drift |
| Keys only need to be globally unique | In React, keys must be stable and unique within their sibling element group |
| `useEffect` is for computing all derived data | Effects primarily synchronize with external systems; derivable data should be computed directly |
| Running render once is sufficient | Frameworks may render multiple times; render should avoid side effects and be predictable |
| A state update mutates the DOM immediately | Frameworks may schedule and batch updates before committing |

## 18. Checklist for Designing Declarative UI Trees

1. Which data determines the UI's content and structure?
2. Which props are component inputs, and which state truly needs to be stored?
3. Are there values that can be derived rather than stored as separate state?
4. Does the component tree divide responsibilities cleanly and avoid unnecessary wrappers?
5. Are loading, empty, error, success, and disabled states all described?
6. Do lists have stable, unique keys based on data identity?
7. Is state placed in the lowest component sufficient for all consumers?
8. Do events emit clear callbacks and update state along a traceable data flow?
9. Is rendering pure, without API calls or external state mutations?
10. Do side effects have cleanup and handle stale asynchronous responses?
11. Do forms have clear controlled/uncontrolled contracts and consistent validation?
12. Do accessibility semantics accurately reflect state?
13. Do tests cover states, transitions, interactions, lists, and async errors?
14. Was performance measured before adding memoization or complex optimizations?

Describing the UI tree from data and state gives an application a unified way to express what the user should see. The component tree organizes structure; props and state supply inputs; conditions and mappings produce branches; event handlers change state; and the UI engine reconciles the new description with the old one to update the display platform. Keeping data flow clear, rendering predictable, and side effects properly bounded makes UIs easier to extend, test, and operate.
