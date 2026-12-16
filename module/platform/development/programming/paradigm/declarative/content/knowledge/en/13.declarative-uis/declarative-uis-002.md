# Distinguishing UI Description from Per-Element Mutation Operations

A user interface can be built from two perspectives. The imperative approach requires the program to locate an element, modify its content, add or remove nodes, update attributes, and manually keep related parts synchronized. The declarative approach describes what the UI should look like when the current data and state hold a given value; the framework takes responsibility for updating the actual UI to reflect that description.

For example, when the quantity of an item in a shopping cart changes, the author does not need to manually find the quantity label, recalculate the total price, toggle the checkout button's state, and update the empty-cart message. You describe these elements based on the current state. When state changes, the framework recomputes the UI tree and applies the necessary updates.

This is the core idea of declarative UI: **describing what the UI should look like given the current data**, rather than writing a sequence of commands that mutate individual elements. Frameworks such as React, Vue, Angular, or Flutter each have their own implementations, yet all support a form of describing UI based on state and component structure.

## 1. The Imperative Approach: Synchronizing Each Element Manually

Suppose a cart page has a list of products, per-product quantities, a total price, and a checkout button. With the plain DOM API, code might update elements directly:

```javascript
const quantityLabel = document.querySelector("#quantity");
const totalLabel = document.querySelector("#total");
const checkoutButton = document.querySelector("#checkout");

let quantity = 1;
let unitPrice = 120_000;

function increaseQuantity() {
  quantity += 1;
  quantityLabel.textContent = String(quantity);
  totalLabel.textContent = formatMoney(quantity * unitPrice);
  checkoutButton.disabled = quantity <= 0;
}
```

The code must know which nodes exist and need updating. When adding a new feature—such as a "You qualify for free shipping" banner—the developer has to locate every place that updates that banner and ensure it runs on every code path that modifies the total price.

As the UI grows, multiple actions may affect the same logical state. If each event handler manually edits part of the DOM, displayed regions easily fall out of sync: the total changes while the checkout button stays disabled; quantity drops to 0 while the product row remains; or a label is updated in one handler branch and forgotten in another.

The DOM API remains useful and necessary in many situations. Problems arise when an application must manually maintain too many relationships between state and visual nodes using scattered commands.

## 2. The Declarative Approach: UI as a Function of State and Props

In declarative UIs, we describe a component by combining input data (props), internal state, and the UI structure to return.

A conceptual model:

\[
UI = render(state, props)
\]

When state or props change, the framework re-evaluates the UI description and updates the necessary parts of the displayed UI. The author focuses on the relationship between data and interface.

Example in React and TypeScript:

```tsx
import { useState } from "react";

type CartItem = {
  id: string;
  name: string;
  unitPrice: number;
  quantity: number;
};

function Cart() {
  const [items, setItems] = useState<CartItem[]>([
    { id: "book", name: "Book", unitPrice: 120_000, quantity: 1 },
    { id: "pen", name: "Pen", unitPrice: 15_000, quantity: 2 },
  ]);

  const total = items.reduce(
    (sum, item) => sum + item.unitPrice * item.quantity,
    0,
  );

  function changeQuantity(id: string, quantity: number) {
    setItems(current =>
      current.map(item =>
        item.id === id ? { ...item, quantity } : item,
      ),
    );
  }

  function removeItem(id: string) {
    setItems(current => current.filter(item => item.id !== id));
  }

  return (
    <section aria-labelledby="cart-title">
      <h2 id="cart-title">Shopping Cart</h2>

      {items.length === 0 ? (
        <p>Your cart is empty.</p>
      ) : (
        <ul>
          {items.map(item => (
            <li key={item.id}>
              <span>{item.name}</span>
              <label>
                Quantity of {item.name}
                <input
                  type="number"
                  min="0"
                  value={item.quantity}
                  onChange={event =>
                    changeQuantity(
                      item.id,
                      Math.max(0, Math.floor(Number(event.target.value) || 0)),
                    )
                  }
                />
              </label>
              <button type="button" onClick={() => removeItem(item.id)}>
                Remove
              </button>
            </li>
          ))}
        </ul>
      )}

      <p>Total: {formatMoney(total)}</p>
      <button type="button" disabled={items.length === 0}>
        Checkout
      </button>
    </section>
  );
}
```

`formatMoney` is assumed to be an available currency-formatting helper in this example. Notably, the list, empty-cart message, total price, and button state are all described from `items`. When `setItems` updates state, React re-renders the component and synchronizes the UI with the new state.

Event handlers still exist: the user clicks a button or edits an input, and the handler requests a state change. However, the handler does not need to locate and modify every related node. It updates the source data; the UI is derived from that data.

## 3. Component Trees Describe UI Structure

Declarative UIs are typically divided into small components, each describing one part of the UI and potentially containing child components.

```text
Application
└── CartPage
    ├── CartHeader
    ├── CartItemList
    │   ├── CartItemRow
    │   └── CartItemRow
    ├── CartSummary
    └── CheckoutButton
```

The component tree is the logical structure of the UI. `CartItemList` describes the list based on items; each `CartItemRow` receives data for one product; `CartSummary` receives the total price; `CheckoutButton` receives whether checkout is allowed.

Child component example:

```tsx
type CartItemRowProps = {
  item: CartItem;
  onQuantityChange: (id: string, quantity: number) => void;
  onRemove: (id: string) => void;
};

function CartItemRow({
  item,
  onQuantityChange,
  onRemove,
}: CartItemRowProps) {
  return (
    <li>
      <span>{item.name}</span>
      <input
        aria-label={`Quantity of ${item.name}`}
        type="number"
        min="0"
        value={item.quantity}
        onChange={event =>
          onQuantityChange(item.id, Number(event.target.value) || 0)
        }
      />
      <button type="button" onClick={() => onRemove(item.id)}>
        Remove
      </button>
    </li>
  );
}
```

The child component does not need to know about the entire application. It receives data and callbacks via props and describes its corresponding UI. This separation gives each piece clear responsibilities and makes testing easier.

## 4. Props and State Serve Two Different Roles

**Props** are data a component receives from its parent component or an external system. Child components typically treat props as read-only inputs. If data needs to change, the child calls a callback passed down by the parent.

**State** is data that changes over time and affects the component's UI. In React, state is updated via setters like `setItems`; in other frameworks, equivalent reactive primitives or stores are used.

Example:

```tsx
function CartPage() {
  const [items, setItems] = useState<CartItem[]>([]);

  return (
    <CartItemList
      items={items}
      onRemove={id =>
        setItems(current => current.filter(item => item.id !== id))
      }
    />
  );
}
```

`CartItemList` receives `items` via props. The state belongs to `CartPage`, which has enough context to decide how to update the list. If multiple sibling components need the same state, state can be lifted to a common parent or managed via an appropriate store/context.

Avoid letting every component keep an independent copy of the same business data if those copies must remain synchronized. Having a single authoritative source of state reduces situations where different parts of the UI show different values.

## 5. Derived State: Computing Values from Source Data

An important principle is not storing state that can be computed directly from other state without a clear reason.

For example, total price is computed from the list of items:

```tsx
const total = items.reduce(
  (sum, item) => sum + item.unitPrice * item.quantity,
  0,
);
```

There is no need to maintain `total` in a separate state variable and remember to update it on every add, remove, or quantity change. Storing both `items` and `total` risks the two drifting apart if one update branch forgets to adjust `total`.

Derived state is data computable from existing state or props. Expensive calculations can be memoized to avoid recomputation when inputs have not changed, but memoization is a performance optimization and should not become an authoritative data source.

## 6. Rendering Should Be Pure and Not Mutate Source Data

The UI description should be deterministic: the same props and state should produce the same UI structure. In React, a component's render logic should avoid side effects and avoid mutating state or props directly.

Avoid doing this:

```tsx
function CartSummary({ items }: { items: CartItem[] }) {
  items.sort((a, b) => a.name.localeCompare(b.name));
  return <p>{items.length} items</p>;
}
```

`sort()` mutates the original array in place. If `items` is a shared prop or state, the component may alter data without its owner knowing. Make a copy instead:

```tsx
function CartSummary({ items }: { items: CartItem[] }) {
  const sortedItems = [...items].sort((a, b) =>
    a.name.localeCompare(b.name),
  );
  return <p>{sortedItems.length} items</p>;
}
```

Similarly, do not call APIs, write to local storage, or arbitrarily mutate the DOM directly inside render. Those actions are side effects and belong in event handlers, effects, or appropriate service layers.

## 7. Reconciliation: Framework Synchronizes Description with Actual UI

When state changes, the framework must update the displayed UI. The general process can be pictured as:

```text
User interacts
        |
        v
Event handler requests state update
        |
        v
Framework schedules render
        |
        v
Create new UI description from props/state
        |
        v
Compare with previous structure per framework rules
        |
        v
Commit changes to actual UI
        |
        v
Run post-commit effects when appropriate
```

In React, determining which changes to commit is commonly called reconciliation. Some frameworks use a virtual DOM; others compile templates into DOM updates or use their own reactive mechanisms. Do not assume all declarative UIs build an identical virtual DOM.

What matters is that the component describes the outcome, while the framework manages synchronizing the UI with the new description according to its contract. The author does not have to look up every related node manually whenever state changes.

Reconciliation also does not mean the framework always finds the absolute minimum number of DOM operations. Frameworks rely on rules and heuristics to update efficiently; component structure, keys, state placement, and rendering patterns still affect performance.

## 8. Keys Help the Framework Identify List Elements

When rendering a list, the framework needs to know which item in the new render corresponds to which item from before. A stable key identifies each item's logical identity.

```tsx
<ul>
  {items.map(item => (
    <CartItemRow key={item.id} item={item} />
  ))}
</ul>
```

`item.id` is a suitable key if it is unique and stable within the list. Avoid using the array index as a key when items can be added, removed, or reordered. With index keys, a component at position 2 might be reused for a different item after a preceding item is removed; internal state or focus can become attached to the wrong data.

A key is metadata for the reconciliation mechanism; in React, `key` is not automatically passed as a prop to the child component. If the component needs the identifier, pass `id={item.id}` separately.

## 9. Conditions and Lists Are Described from Data

A UI typically has different states: loading, populated, empty, error, or unauthorized. Instead of toggling DOM visibility with scattered commands, each branch can be described directly:

```tsx
type Order = {
  id: string;
  code: string;
};

function OrdersPanel({
  loading,
  error,
  orders,
}: {
  loading: boolean;
  error: string | null;
  orders: Order[];
}) {
  if (loading) return <p role="status">Loading orders…</p>;
  if (error) return <p role="alert">Failed to load: {error}</p>;
  if (orders.length === 0) return <p>No orders yet.</p>;

  return (
    <ul>
      {orders.map(order => (
        <li key={order.id}>{order.code}</li>
      ))}
    </ul>
  );
}
```

Each data state corresponds to a clear UI description. This helps prevent half-loading, half-error UI states or displaying stale data while a new request is running.

For complex states, a state machine can replace multiple independent booleans. For instance, `status: "idle" | "loading" | "success" | "error"` prevents nonsensical combinations like `loading=true` while `error` is set and data is treated as successful.

## 10. Declarative Forms: Binding Input Values to State

In a controlled form, an input's displayed value comes from state; when the user types, an event handler updates state. Thus, state is the source of truth for the form value.

```tsx
function SearchBox() {
  const [query, setQuery] = useState("");

  return (
    <form onSubmit={event => {
      event.preventDefault();
      searchOrders(query);
    }}>
      <label htmlFor="order-query">Order code</label>
      <input
        id="order-query"
        value={query}
        onChange={event => setQuery(event.target.value)}
      />
      <button type="submit" disabled={query.trim() === ""}>
        Search
      </button>
    </form>
  );
}
```

The search button is disabled based on `query`. When state changes, both the input value and the button state re-render from a single source.

Uncontrolled inputs let the DOM hold the value itself, and the application reads it when needed, typically via a ref or `FormData`. This is also valid and can fit simple forms or third-party integrations. The difference is that the application does not control every value change via state. Choose intentionally rather than mixing approaches and making form data hard to track.

## 11. Event Handlers Express Intent to Change State

Declarative UIs do not remove events. Users still click, type, drag-and-drop, or submit forms. Event handlers translate those interactions into requests to update state or invoke business actions.

Example:

```tsx
<button onClick={() => setQuantity(current => current + 1)}>
  Increase quantity
</button>
```

The handler does not need to know which node holds the quantity label. It only updates state; any visible parts depending on that state reflect the new value automatically.

For updates depending on previous state, prefer functional updates like `setQuantity(current => current + 1)`. This avoids relying on a potentially stale state value captured in a closure during consecutive updates.

## 12. Effects and Imperative Escape Hatches

Not everything can be expressed as a UI tree. An application may need to synchronize with external systems: registering event listeners, opening WebSocket connections, initializing maps, playing video, or calling APIs. This is where side effects and imperative operations remain necessary.

In React, `useEffect` is commonly used to synchronize a component with an external system after rendering is committed:

```tsx
import { useEffect, useState } from "react";

function ConnectionStatus({ roomId }: { roomId: string }) {
  const [connected, setConnected] = useState(false);

  useEffect(() => {
    const connection = createRoomConnection(roomId);
    connection.on("connected", () => setConnected(true));
    connection.on("disconnected", () => setConnected(false));
    connection.connect();

    return () => {
      connection.disconnect();
    };
  }, [roomId]);

  return <p>{connected ? "Connected" : "Disconnected"}</p>;
}
```

When `roomId` changes, the effect re-runs according to its dependencies; cleanup closes the old connection before synchronizing with the new room. The example assumes `createRoomConnection` is an application API.

Effects should have a clear goal of synchronizing with an external system. Do not use an effect merely to compute values derivable from state or props:

```tsx
// No need for extra state and an effect just to compute the total.
const total = items.reduce(
  (sum, item) => sum + item.unitPrice * item.quantity,
  0,
);
```

Refs are also a controlled imperative escape hatch—for focusing an input, measuring element dimensions, or passing a DOM node to an external library. Use refs when interacting with a specific instance; do not turn refs into a replacement for state-driven rendering.

## 13. State Should Not Be Mutated Directly

In immutable state models, updates produce new values rather than modifying shared objects or arrays in place.

Avoid:

```tsx
items[0].quantity += 1;
setItems(items);
```

Here, the same array and object are mutated in place. The framework or reference-comparison checks may fail to detect the change; moreover, other components holding references to that object are also affected.

Create a new updated value instead:

```tsx
setItems(current =>
  current.map(item =>
    item.id === targetId
      ? { ...item, quantity: item.quantity + 1 }
      : item,
  ),
);
```

Immutable state makes comparison, memoization, change history, and testing more predictable. Some libraries provide syntax that looks like mutation while producing copies underneath; make sure you understand that library's contract.

## 14. Accessibility Is Part of the UI Description

Declarative UIs are not just about describing colors and positions. Semantic HTML structure, form labels, disabled states, error messages, and focus order are also part of the expected output.

For example:

- Use `<button>` for triggerable actions rather than `<div>` just for click convenience.
- Associate `<label>` with inputs so field names are recognizable to assistive technologies.
- Use `role="status"` for appropriate progress updates and `role="alert"` for error messages that need announcement.
- Preserve sensible focus behavior after adding or removing elements.
- Do not use color alone to convey errors or success states.

Because the UI is described from state, attributes such as `aria-expanded`, `aria-invalid`, `aria-pressed`, or `disabled` can be declared directly from data. This keeps the visual UI and assistive UI reflecting the same logical state.

## 15. Declarative Does Not Mean Logic-Free

Components can still contain conditions, computations, and event handlers. Declarativeness lies in how the relationship between state/props and UI is described, not in eliminating all statements from the program.

For example, a condition:

```tsx
{isAdmin ? <AdminPanel /> : <ReadOnlyPanel />}
```

declares which component appears based on current permissions. The code uses a conditional expression, without writing commands to construct nodes, locate old nodes, and remove unneeded ones.

Likewise, a component can invoke formatting functions, calculations, or selectors to build a view model. Keep complex business logic in an appropriate module or domain layer, letting components focus on presentation and interaction.

## 16. Declarative UIs Are Not Automatically Fast

Frameworks manage updates, yet state and component structure still determine render cost.

Several principles:

- Keep state as close to where it is used as possible so changes do not re-render unnecessarily broad scopes.
- Split components along logical responsibilities and data boundaries.
- Use stable keys for lists.
- Avoid duplicate state and unnecessary synchronization effects.
- Memoize when measurements show repeated computation or rendering is genuinely costly.
- Paginate or virtualize large lists instead of creating tens of thousands of nodes at once.
- Avoid passing fresh objects/functions on every render if doing so actually breaks memoization on an expensive child component; do not add memoization mechanically.

Do not optimize purely on intuition. Use a profiler and measure against realistic data to locate costly components or calculations.

## 17. Comparing Several UI Frameworks

Frameworks differ in syntax and update models, yet all express UI based on data:

| Technology | Common description style | High-level update mechanism |
|---|---|---|
| React | Components return JSX from props/state | Reconciliation and committing necessary changes |
| Vue | Templates combined with reactive state | Dependency tracking updates dependent parts |
| Angular | Template binding with component state | Change detection updates views from data |
| Svelte | Components/templates with reactive state | Compiler/runtime generates updates for dependents |
| Flutter | Widget tree built from state | Framework updates/renders widgets and render objects |

Do not conflate implementations. For instance, Vue and Svelte may track dependencies at a finer granularity, React typically re-evaluates components on state/prop changes and runs reconciliation, while Flutter describes a widget tree rather than creating DOM nodes. At the conceptual level, the commonality is that the author describes UI output from data, and the framework handles synchronization with the display platform.

## 18. Testing Behavior Instead of Internal DOM Commands

Because components describe UI from state, tests should focus on what the user can see and do:

| Action | Outcome to verify |
|---|---|
| Increase quantity | Quantity and total price update |
| Remove the last item | Empty-cart message appears; checkout button becomes disabled |
| Enter search keyword | Input value and search button state reflect the query |
| Load data | Appropriate loading, success, or error state appears |
| Reorder list | Item data and per-item state remain bound to the right key |
| Keyboard user | Controls can be focused and activated in a logical order |
| External connection drops | Connection status displays accurately and cleanup runs |

Avoid asserting too tightly on component render counts or internal DOM command counts unless those are part of a framework guarantee. Implementation details can change across versions without altering user behavior.

## 19. When Are Direct Imperative Operations Needed?

Imperative operations remain appropriate in several situations:

- Integrating third-party libraries that require a specific DOM node or instance.
- Focusing, scrolling, measuring dimensions, or controlling media playback.
- Working with canvas, WebGL, or browser APIs not modeled as ordinary components.
- Optimizing a specialized update path after measuring and understanding its impact.

Keep such operations confined to small boundaries. The outer component can still accept declarative props/state; the imperative integration only synchronizes the special resource when inputs change and cleans it up when no longer needed.

If multiple places directly mutate the same framework-managed node, the framework and imperative code can overwrite one another. Define clearly who owns each node and its lifecycle.

## 20. Shifting from DOM Mutation to State-Driven Thinking

When migrating a screen from imperative to declarative, you can follow these steps:

1. Identify the business data serving as the source for the UI.
2. List the state that genuinely needs storage; separate computable values into derived data.
3. Split the UI into components by responsibility and data inputs.
4. Describe loading, empty, error, success, and permission states.
5. Convert event handlers into state updates or business action calls.
6. Use stable keys for lists and update state immutably.
7. Move external integrations into effects/refs or dedicated modules, with cleanup where needed.
8. Test behavior and accessibility from the user's perspective.

You do not have to rewrite an entire application at once. Regions can be migrated incrementally, provided DOM and state ownership boundaries remain clear while both approaches coexist.

## 21. Questions for Reading a Declarative Component

When reviewing a component, ask:

1. Which props are external inputs and which state is owned by the component?
2. Through which conditions is the UI derived from state/props?
3. Is there duplicate data that could be computed from current state?
4. Which source of state do event handlers update?
5. Do lists have stable and unique keys?
6. Does render mutate props/state or perform side effects?
7. Which external system does an effect synchronize with, and does it have proper cleanup?
8. Are loading, empty, error, and disabled states fully described?
9. Do semantic HTML and accessibility accurately reflect state?
10. Are any imperative operations mutating nodes managed by the framework?

Distinguishing UI description from per-element mutation keeps a clear source of state and lets the framework handle UI synchronization. Authors still handle events, call services, and integrate external APIs, while displayed regions are described as results of current data. As a result, when state changes, the entire affected interface reflects the same logical state without maintaining fragmented DOM-editing commands.
