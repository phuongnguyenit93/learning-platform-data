# Side Effects, Lifecycles, and Work Outside Rendering

Declarative UIs describe what to display from current state: components receive data, compute content, and return a UI tree. Yet real applications must perform much work outside rendering: calling APIs, registering event listeners, opening WebSocket connections, running timers, synchronizing with charting libraries, logging analytics, or updating page titles.

These tasks interact with the outside world and typically produce **side effects**. They must be placed in the right part of a component's lifecycle so they do not run repeatedly by accident, leak resources, or update state after a component has left the interface.

The guiding principle is keeping rendering predictable: given the same props and state, a component should describe the same UI. Side effects belong in event handlers when reacting directly to user actions, or in effect/lifecycle mechanisms when synchronizing the UI with an external system.

## 1. Render Describes the UI, Not Controlling the Outside World

In the declarative model, a component receives inputs and describes the result:

~~~jsx
function Greeting({ name }) {
  return <h1>Hello, {name}</h1>;
}
~~~

This component does not manually find a DOM element and replace its text. When `name` changes, the framework re-runs render and updates the DOM appropriately.

Render should focus on:

- Reading props, state, and context.
- Computing derived values from those inputs.
- Describing elements, attributes, and relationships among components.
- Returning an equivalent UI description when inputs are unchanged.

Render should not:

- Call APIs or persist data to a server.
- Register global event listeners.
- Start timers or open WebSockets.
- Log analytics every time the component renders.
- Mutate global variables or modify shared data in place.
- Manipulate the DOM outside the framework's update mechanism.

The example below places side effects directly inside render:

~~~jsx
function BadCounter({ count }) {
  document.title = "Count: " + count;
  fetch("/api/visit");
  return <p>{count}</p>;
}
~~~

A component may render many times due to state, props, context, concurrent rendering, or framework checks. Therefore, one render pass does not equal one time the user sees the UI. Placing requests or analytics inside render can send them repeatedly, even when a render pass is discarded before commit.

## 2. Distinguishing Render, Event Handlers, and Effects

These three places serve distinct purposes:

| Execution place | When it runs | What it is used for |
|---|---|---|
| Render | When the framework computes UI from props/state/context. | Computing values and describing the interface. |
| Event handler | When the user or system triggers a specific event. | Reacting to clicks, submits, selections, drag-and-drop, or key presses. |
| Effect/lifecycle | After the UI commits or as the component crosses a lifecycle phase. | Synchronizing with external systems, subscribing, and cleaning up resources. |

For example, saving an order is an action confirmed by the user, so the request belongs in a handler:

~~~jsx
function SaveButton({ order }) {
  async function handleSave() {
    await fetch("/api/orders", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(order)
    });
  }

  return <button onClick={handleSave}>Save order</button>;
}
~~~

Placing the POST request inside an effect merely because the component mounted can submit duplicate orders if the component remounts or dependencies change. An event handler expresses the true intent: send only when the user triggers save. For operations susceptible to retries or duplicate clicks, the API still needs server-side idempotency.

Conversely, synchronizing the page title with displayed state is tied to UI state and fits in an effect:

~~~jsx
function PageTitle({ title }) {
  useEffect(() => {
    document.title = title;
  }, [title]);

  return <h1>{title}</h1>;
}
~~~

Here the effect synchronizes an external system (the document title) with the current `title` value.

## 3. Component Lifecycles and When Effects Run

Exact naming depends on the framework, yet components generally pass through these high-level phases:

1. **Initialization:** the framework creates an instance or sets initial state.
2. **Render:** computes the UI from current inputs.
3. **Commit/mount:** the framework applies changes to the DOM or UI tree.
4. **Update:** props/state/context change, the component re-renders, and the framework commits the delta.
5. **Unmount/dispose:** the component leaves the UI tree and must release resources.

In React, `useEffect` runs after React commits UI changes. Before re-running an effect due to changed dependencies, React invokes the cleanup from the previous effect run. When the component unmounts, cleanup runs as well.

~~~jsx
useEffect(() => {
  const connection = createConnection(serverUrl, roomId);
  connection.connect();

  return () => {
    connection.disconnect();
  };
}, [serverUrl, roomId]);
~~~

Each setup/cleanup pair corresponds to one connection configuration. When `serverUrl` or `roomId` changes, the old connection is closed before the new effect opens a new connection. When the component unmounts, the current connection is closed.

This is a more accurate mental model than viewing an effect as a callback that "runs once after mount": an effect describes how to start synchronizing and how to stop synchronizing when inputs change or the component is removed.

## 4. Setup and Cleanup Must Come in Pairs

Many side effects allocate a resource or register a long-lived subscription. They need matching cleanup.

| Setup | Corresponding cleanup |
|---|---|
| `addEventListener` | `removeEventListener` |
| `setInterval` / `setTimeout` | `clearInterval` / `clearTimeout` while still pending |
| Open WebSocket | Close socket |
| Subscribe to store/event bus | Unsubscribe |
| Create observer | `disconnect`/`unobserve` |
| Open connection or session | Close connection/session |
| Initialize third-party library widget | Destroy widget or dispose instance |

Resize event listener example:

~~~jsx
useEffect(() => {
  function handleResize() {
    setWidth(window.innerWidth);
  }

  window.addEventListener("resize", handleResize);
  handleResize();

  return () => {
    window.removeEventListener("resize", handleResize);
  };
}, []);
~~~

Without `removeEventListener`, each mount can leave an orphaned listener behind. Upon remounting, the old listener continues firing and can retain references to obsolete state or objects.

Cleanup must pass the exact function reference and matching registration options. Creating a new function inside `removeEventListener` prevents the browser from recognizing it as the registered listener.

### Cleanup Cannot Always Undo a Side Effect

Some operations can be stopped or released, such as timers and subscriptions. However, sending emails, writing audit logs, charging payments, or creating server records cannot be "undone" merely by cleanup on unmount.

Therefore:

- User-initiated business actions belong in event handlers or appropriate business layers.
- Effects are primarily for setting up and tearing down synchronization with external systems.
- Operations susceptible to re-execution require idempotency or deduplication locks at the appropriate layer.
- Never use cleanup as a rollback mechanism for business transactions.

## 5. Effect Dependencies and Stale Closures

Effects commonly read props, state, or functions from component scope. Those values must be declared in the dependency array according to framework/linter rules. When a dependency changes, the effect re-runs to synchronize with the new value.

~~~jsx
function SearchBox({ query }) {
  useEffect(() => {
    document.title = "Search: " + query;
  }, [query]);

  return <p>Searching: {query}</p>;
}
~~~

Omitting `query` from dependencies leaves the effect capturing an older `query` inside its closure. This is a stale closure bug: the callback continues reading the state/props snapshot from when it was created, even though the UI displays a newer value.

### Do Not Use an Empty Dependency Array to Hide Real Dependencies

~~~jsx
function UserPanel({ userId }) {
  useEffect(() => {
    loadUser(userId);
  }, []); // Likely wrong: userId changes yet the effect never re-runs

  return null;
}
~~~

If `userId` changes, the effect keeps using the initial ID. The right approach is declaring the dependency:

~~~jsx
useEffect(() => {
  loadUser(userId);
}, [userId]);
~~~

If an effect re-runs too often because an object or function is recreated on every render, check whether that value can be constructed inside the effect, replaced with primitive dependencies, or stabilized using an appropriate mechanism. Never strip dependencies from the list solely to make an effect run less often; doing so leaves data out of sync.

## 6. Calling APIs and Handling Asynchronous Work

Data fetching is a common effect example because it synchronizes the UI with an external data source. Two issues must be handled:

- The component or dependencies may change while an older request is still in flight.
- An older request may finish after a newer request and overwrite fresher results.

Example using `AbortController`:

~~~jsx
function UserProfile({ userId }) {
  const [user, setUser] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    const controller = new AbortController();

    async function load() {
      setError(null);
      setUser(null);

      try {
        const response = await fetch(
          "/api/users/" + userId,
          { signal: controller.signal }
        );

        if (!response.ok) {
          throw new Error("Unable to load profile");
        }

        const data = await response.json();
        setUser(data);
      } catch (err) {
        if (err.name !== "AbortError") {
          setError(err);
        }
      }
    }

    load();
    return () => controller.abort();
  }, [userId]);

  if (error) return <p>Error loading data</p>;
  if (!user) return <p>Loading...</p>;
  return <h1>{user.name}</h1>;
}
~~~

When `userId` changes or the component unmounts, cleanup aborts the old request. This example illustrates the principle; in larger applications, consider a server-data management library such as a query cache to handle caching, deduplication, retries, invalidation, and consistent loading/error states.

`AbortController` cancels the request on the client side if the API supports abort signals; it does not guarantee the server has not already received or processed the request. For write operations, still design idempotent APIs and handle outcomes per the server contract.

### Avoiding Race Conditions When Requests Complete Out of Order

If an API or task does not support aborting, use an active flag marking whether the result is still valid:

~~~jsx
useEffect(() => {
  let active = true;

  loadData(key).then(result => {
    if (active) {
      setData(result);
    }
  });

  return () => {
    active = false;
  };
}, [key]);
~~~

The `active` flag prevents an older callback from updating state after its corresponding effect was cleaned up. For multiple concurrent requests or complex workflows, request IDs or library-provided cancellation mechanisms can be used.

## 7. Timers, Subscriptions, and Long-Lived Connections

### Timers

Timers must be created and cleared in alignment with the effect lifecycle:

~~~jsx
useEffect(() => {
  const timerId = setInterval(() => {
    setNow(Date.now());
  }, 1000);

  return () => clearInterval(timerId);
}, []);
~~~

Without `clearInterval`, the timer keeps firing even after the component disappears from view. If the effect depends on update cadence or resource ID, cleanup must clear the old timer before creating a new one.

### Subscriptions

~~~jsx
useEffect(() => {
  const unsubscribe = eventBus.subscribe("order.updated", event => {
    setOrder(event.order);
  });

  return unsubscribe;
}, [eventBus]);
~~~

Subscriptions must unsubscribe to prevent duplicate event delivery or retaining unmounted components in memory. If `eventBus` changes, the old subscription must be canceled before subscribing to the new bus.

### WebSockets

WebSocket connections outlive any single render. Effects should open connections based on URL or channel, and close them when configuration changes or the component unmounts. Consider retries, backoff, heartbeats, authentication, and message handling in a dedicated service layer if multiple components share one connection.

Do not open a new WebSocket on every render. Nor should individual components open separate connections if the application should share one session or multiplex channels.

## 8. Synchronizing with DOM Libraries or External Systems

Some charting, mapping, rich-text editor, or widget libraries require direct DOM access. In such cases, a declarative component can establish a bridge to the imperative library:

~~~jsx
function Chart({ data }) {
  const containerRef = useRef(null);
  const chartRef = useRef(null);

  useEffect(() => {
    const chart = createChart(containerRef.current);
    chartRef.current = chart;

    return () => {
      chart.destroy();
      chartRef.current = null;
    };
  }, []);

  useEffect(() => {
    chartRef.current?.setData(data);
  }, [data]);

  return <div ref={containerRef} />;
}
~~~

The first effect creates and destroys the chart instance. The second effect synchronizes updated data into the active chart. The component still describes the container's placement via JSX; the external library takes responsibility for drawing inside the handed-over DOM region.

Only let the external library own DOM regions explicitly delegated by the framework. If both the framework and the library mutate the same DOM subtree, they can conflict and leave the UI unpredictable.

### `useEffect` and `useLayoutEffect`

In React:

- `useEffect` fits most external synchronization tasks that do not need to block the browser from painting a frame.
- `useLayoutEffect` runs synchronously after DOM commit and before browser paint; it fits cases needing layout measurement followed by immediate UI adjustment to avoid flicker.

`useLayoutEffect` can block painting and degrade smoothness if work is heavy. Use it only when measuring or adjusting layout before the user sees the frame is genuinely required.

## 9. Side Effects in SSR and Hydration

With server-side rendering (SSR), the framework renders HTML on the server before sending it to the browser. The server environment lacks full browser APIs such as `window`, `document`, `localStorage`, or a live DOM.

Accordingly:

- Do not read `window`/`document` directly during render if the component can run on the server.
- Do not access `localStorage` during render without a compatible abstraction layer.
- Effects run on the client after the component mounts/commits per framework mechanics; effects do not produce SSR HTML.
- Data needed for initial HTML should be fetched via the framework's server data-loading or loader mechanisms.
- Server render output and the client's initial render must be compatible to avoid hydration mismatches.

For example, instead of reading screen width inside render, use an effect to update after mount:

~~~jsx
function ViewportWidth() {
  const [width, setWidth] = useState(null);

  useEffect(() => {
    function update() {
      setWidth(window.innerWidth);
    }

    update();
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, []);

  return <p>{width === null ? "Determining..." : width}</p>;
}
~~~

The initial render shows an identical neutral state on server and client; only after mounting does the effect read the window width.

## 10. Repeated Renders, Strict Mode, and Idempotency

Frameworks can re-render components multiple times to reflect new state, verify purity, or optimize updates. In React Strict Mode during development, React intentionally runs an extra setup → cleanup → setup cycle on effects to expose logic missing proper cleanup.

This reveals bugs such as:

- Registering a listener twice while removing it only once.
- Opening two connections without closing the first.
- Creating a timer that is never cleared.
- Sending write requests from an effect and creating duplicate records.
- Assuming an effect executes only once across the entire application lifetime.

A well-written effect must set up and clean up consistently. If setup re-runs, external system state must still be accurate after the setup/cleanup cycle completes.

Idempotency means performing the same operation multiple times does not alter the final outcome unexpectedly. Not every setup is naturally idempotent; design APIs or integration layers to avoid duplicating resources. For server writes, use idempotency keys or pre-creation state checks when business rules demand it.

Do not disable Strict Mode merely to hide duplicate side effects. Fix the setup/cleanup pair or move user-triggered actions into event handlers.

## 11. Effects Are Not the Place for All Computations

A common design mistake is using an effect to compute a value derivable directly from props or state.

~~~jsx
function Cart({ items }) {
  const [total, setTotal] = useState(0);

  useEffect(() => {
    setTotal(items.reduce((sum, item) => sum + item.price, 0));
  }, [items]);

  return <p>Total: {total}</p>;
}
~~~

`total` is derived from `items`. The effect introduces an extra state update and can cause the UI to display an outdated value for one render before syncing.

Compute it directly during render:

~~~jsx
function Cart({ items }) {
  const total = items.reduce((sum, item) => sum + item.price, 0);
  return <p>Total: {total}</p>;
}
~~~

If the computation is genuinely expensive, use an appropriate memoization mechanism to skip recalculation when inputs are unchanged. Never use an effect merely to sync two states when one can be derived from the other.

Reserve effects for synchronizing with external systems: DOM, network, subscriptions, timers, browser APIs, or imperative libraries.

## 12. Choosing Between Event Handlers, Effects, or Dedicated Services

| Need | Suitable location | Reason |
|---|---|---|
| Submitting a form on user click | Event handler or framework action | Action tied to a clear event. |
| Logging analytics when user clicks a button | Event handler | Avoids logging on every render. |
| Syncing `document.title` with page title | Effect/lifecycle | Value tracks props/state. |
| Registering a resize listener | Effect/lifecycle | Has setup and cleanup tied to component. |
| Opening a WebSocket on entering a room | Effect or shared service | Connection depends on room and must close on exit. |
| Computing total from product list | Render/selector/memoization | Pure computation over existing data. |
| Polling data across multiple screens | Data service/query cache | Prevents each component from spawning separate timers and requests. |
| Sending emails or charging payments | Event handler calling service/API | Business action with side effects that cleanup cannot undo. |
| Registering app-wide resources | Application/service lifecycle | Lifetime outlives any individual component. |

Not every side effect belongs inside a component. When multiple components share a subscription or cache, placing it in a service or store with an explicit lifecycle is usually easier to control.

## 13. Common Mistakes and Fixes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling APIs inside render | Duplicate requests or requests fired for discarded renders. | Use event handlers or an appropriate data-loading mechanism. |
| Effect missing cleanup | Leaked listeners, timers, or connections. | Return cleanup matching setup. |
| Missing dependencies | Effect reads stale props/state. | Declare all dependencies and check for stale closures. |
| Dependencies always changing due to new objects/functions | Effect re-runs continuously. | Construct values inside effect or stabilize dependencies when needed. |
| Using effects to compute derived data | Extra state and unnecessary intermediate renders. | Compute inside render or selectors. |
| Stale request overwriting newer result | UI displays wrong data. | Abort request or check request ID/`active` flag. |
| Firing write actions from mount effect | Can create duplicate records or transactions. | Move action to event handler and protect with server-side idempotency. |
| Accessing browser APIs during SSR render | Crashes because `window`/`document` do not exist. | Access only after mount or use separate server/client APIs. |
| Using cleanup to undo business actions | Emails, payments, or external actions cannot be reversed. | Design explicit commands, compensation, or business APIs. |

## 14. Testing Side Effects and Lifecycles

Testing declarative components requires verifying both UI rendering and external system interactions.

### Testing Rendering

- Do identical props/state yield equivalent UI descriptions?
- Does render avoid calling APIs, logging analytics, or mutating global variables?
- Do derived values stay accurate when inputs change?
- Are initial server and client renders compatible?

### Testing Effects and Cleanup

- On mount, is a listener/timer/subscription registered exactly once per setup cycle?
- When dependencies change, is the old resource cleaned up before creating the new resource?
- On unmount, are listeners, timers, sockets, and observers released?
- Does running setup → cleanup → setup leave the final state clean?

### Testing Asynchrony

- Does a request finishing after unmount avoid updating state?
- Does an older request finishing after a newer request avoid overwriting results?
- Are aborts handled gracefully without showing false errors?
- How are network errors, timeouts, retries, and invalid responses represented?

### Tools and Strategies

- Use fake timers to test timers deterministically without waiting in real time.
- Use mock servers or request interception to control responses and completion order.
- Use fake event emitters/WebSockets to verify subscribe and unsubscribe behavior.
- Assert that listeners or connections are closed after unmount.
- Enable React Strict Mode in test/development environments to catch unbalanced setup/cleanup pairs.
- Verify write operations via idempotency checks or request-count assertions at the right layer.

Avoid asserting solely on render counts to infer how many times a side effect executed. Render, commit, effects, and events are distinct phases.

## 15. Process for Designing a Side Effect

Before adding an effect, answer:

1. Which external system needs synchronization: DOM, network, timer, event bus, or another library?
2. Is this triggered by a specific user action or by a UI value changing?
3. Can this live in an event handler or data-loading layer instead of an effect?
4. Which values govern the task's lifetime and belong in dependencies?
5. What resources does setup allocate, and what will cleanup release?
6. If setup runs again, is the outcome still valid without creating duplicates?
7. If a request finishes late or the component unmounts, how should the callback behave?
8. Can this work be shared across components and moved into a service/store?
9. How do SSR, hydration, retries, and network failures affect it?
10. Can setup, cleanup, and async behavior be tested deterministically?

An easy-to-remember lifecycle model:

~~~text
Props / State
     |
     v
   Render -----------------> UI description
     |
     v
   Commit
     |
     v
   Effect setup -----------> External system
     |                            |
     | dependency changes         |
     v                            |
   Cleanup <----------------------+
     |
     v
   Setup with new inputs
     |
     v
   Unmount -> Cleanup
~~~

This diagram illustrates the high-level effect lifecycle; exact execution timing and cleanup mechanisms depend on the framework. In React, effect setup runs after commit, and cleanup runs before the next setup or when the component unmounts.

## Key Takeaways

Declarative UIs should keep rendering pure and predictable. Event handlers process user-initiated actions; effects/lifecycles synchronize components with external systems and must include matching cleanup. Declare dependencies accurately, handle async requests and race conditions, keep irreversible business actions out of effects, and test setup, cleanup, unmounting, and SSR. Side effects placed at the right lifecycle boundaries keep UIs stable, prevent resource leaks, and preserve the benefits of the declarative model.
