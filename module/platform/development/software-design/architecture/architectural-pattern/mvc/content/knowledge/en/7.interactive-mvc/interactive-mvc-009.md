# Managing Subscriptions and Releasing Resources

In an interactive MVC application, components frequently subscribe to events or observe state changes to update the UI. For example, a View listens for button clicks, a Controller observes changes on a Model, a UI component observes viewport dimensions, or the app receives new data via WebSocket. These subscriptions enable real-time responsiveness, yet they also create links and retain references between objects.

When a screen or UI component is no longer in use, the subscriptions and resources belonging to it must be released. Otherwise, stale callbacks may keep executing, single events may be handled multiple times, requests may continue consuming resources, and off-screen UI objects remain pinned in memory. Therefore, managing subscription lifecycles and releasing resources is an integral part of interactive MVC design.

## 1. What Are Subscriptions and Resources?

A **subscription** is when a component registers with an emitter to receive future events or changes. The emitter can be a Model, event emitter, DOM element, observable, WebSocket, or notification service.

Examples:

- A View subscribes to `click` events from a confirmation button.
- A Controller subscribes to state changes from a Model to update the UI.
- A widget subscribes to resize events from `ResizeObserver`.
- A screen subscribes to incoming messages from a WebSocket.
- A component subscribes to results from a data stream or reactive library.

A **resource** is anything the application creates, opens, or acquires that must be managed over a period of time. A resource can be a listener, timer, network connection, stream, file handle, observer, subscription, or an object retaining references to multiple other components.

**Unsubscribe / dispose / close** are operations that stop receiving events or release resources. Method names depend on the API, yet the goal is the same: ending resource usage when the owner's lifecycle ends.

| Concept | Meaning | Example |
|---|---|---|
| Subscribe | Start receiving events or changes | `model.subscribe(listener)` |
| Unsubscribe | Stop receiving events | Calling the returned unsubscribe function |
| Dispose | End a component's lifecycle and clean up its resources | `view.dispose()` |
| Close | Close an open stateful resource | `socket.close()` or `stream.close()` |
| Abort / cancel | Request stopping an ongoing operation | `AbortController.abort()` |

A subscription is not just a callback. The emitter typically stores callbacks in a list or similar structure. Without removing the callback, the emitter continues holding a reference to the function; that function may retain the View, Controller, or DOM nodes in its closure. This is a common cause of memory leaks.

## 2. Roles of Model, View, and Controller

In an interactive MVC application, each component can create or own different subscriptions:

| Component | Typical Subscriptions | Responsibility at End of Lifecycle |
|---|---|---|
| Model | Listeners watching data changes, subscriptions to external data sources | Stop emitting events or close Model-owned resources when the Model itself is destroyed |
| View | DOM event listeners, observers, display timers | Remove listeners, disconnect observers, and stop timers when the View is unmounted |
| Controller | Observing Model, listening to View events, coordinating async requests | Cancel subscriptions, abort Controller-owned work, and tear down created links |
| Application / composition root | Shared resources such as connections, event buses, or background services | Close shared resources when the application shuts down |

An important rule is that **the component creating or taking ownership of a resource must define where and when it is released**. Components merely borrowing or using a shared resource must not arbitrarily close that resource.

For example, a View subscribes to changes from a shared Model. When the View disappears, the View must cancel its own subscription. It must not destroy the entire Model if other Views or tasks still use that Model.

## 3. Lifecycle of a UI Component

An interactive component typically goes through four phases:

1. **Create:** instantiate the object, receive dependencies, and prepare initial state.
2. **Mount / attach:** register event listeners, subscribe to the Model, start observers or needed work.
3. **Active:** receive events, update state, and respond to interactions.
4. **Unmount / detach / dispose:** stop receiving events, cancel subscriptions, stop ongoing work, and release resources owned by the component.

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Mounted: mount()
    Mounted --> Active: registration complete
    Active --> Active: events / state changes
    Active --> Disposed: dispose()
    Mounted --> Disposed: early dispose
    Disposed --> [*]
```

`mount()` and `dispose()` should have clear behavior. If a component can be mounted multiple times across the application lifecycle, decide whether mounting a second time is valid or whether a new instance must be created. Never let each mount automatically add another listener without preventing duplicate registration.

### Why must cleanup happen on time?

Suppose a user opens an order detail page and then navigates to another page. If the old Controller stays subscribed to a shared Model, every Model update still triggers the old View. This can cause bugs:

- Updating DOM nodes already detached from the document.
- Callbacks operating on stale state or irrelevant data.
- A single action executing multiple times due to duplicated listeners.
- View objects not being collected by the garbage collector because emitters still reference them.
- Timers, connections, or requests continuing to run even though the user no longer sees the component.

Cleanup is not just for saving memory. It also guarantees interaction flow correctness and prevents unintended side effects after a component's lifecycle has ended.

## 4. Subscribing and Unsubscribing from Model Changes

A Model can expose a `subscribe()` method so other components receive notifications when state changes. A clean contract usually returns an unsubscribe function so the subscriber can end the subscription itself.

Simple JavaScript Model example:

```javascript
class OrderModel {
  #state;
  #listeners = new Set();

  constructor(initialState) {
    this.#state = { ...initialState };
  }

  getSnapshot() {
    return { ...this.#state };
  }

  subscribe(listener) {
    let active = true;
    const subscription = { listener };
    const unsubscribe = () => {
      if (!active) return;
      active = false;
      this.#listeners.delete(subscription);
    };

    this.#listeners.add(subscription);
    try {
      listener(this.getSnapshot());
    } catch (error) {
      unsubscribe();
      throw error;
    }
    return unsubscribe;
  }

  update(patch) {
    this.#state = { ...this.#state, ...patch };
    for (const subscription of [...this.#listeners]) {
      try {
        subscription.listener(this.getSnapshot());
      } catch (error) {
        console.error("Model listener failed", error);
      }
    }
  }
}
```

In the example, `subscribe()` returns a function that can be called multiple times safely without error. The Model emits a new snapshot when state changes. Iterating over a copy of the listener list while emitting keeps the loop stable if a listener unsubscribes during event handling.

The Controller can subscribe to Model updates and forward snapshots to the View:

```javascript
class OrderController {
  #stopWatching = null;

  constructor(model, view) {
    this.model = model;
    this.view = view;
  }

  mount() {
    if (this.#stopWatching) return;

    this.#stopWatching = this.model.subscribe(state => {
      this.view.render(state);
    });
  }

  dispose() {
    this.#stopWatching?.();
    this.#stopWatching = null;
  }
}
```

The Controller holds onto the unsubscribe function because the Controller created the subscription. When the Controller's lifecycle ends, it invokes that function and clears the reference. If the Model continues to be used elsewhere, the Model keeps working normally.

### Subscriptions should have a clear contract

When designing a subscription API, clarify:

- Is the callback called immediately with current state, or only on subsequent changes?
- Does the callback receive an immutable snapshot, a data copy, or a reference to internal state?
- Can the unsubscribe function be called multiple times?
- If one listener throws an error, do remaining listeners continue to be called?
- Is notification order guaranteed?
- Do subscriptions automatically terminate when the emitter is closed?

These conventions let components share an observation mechanism without guessing emitter behavior.

## 5. Managing DOM Event Listeners in the View

Views often register DOM events to receive user interactions. With `addEventListener`, listeners can be removed with `removeEventListener`, provided the exact same function reference and matching `capture` option are passed.

Common mistake example:

```javascript
button.addEventListener("click", () => controller.confirm());

// Cannot remove by creating a new arrow function:
button.removeEventListener("click", () => controller.confirm());
```

Those two arrow functions are two distinct function objects. Therefore, the `removeEventListener` call does not remove the original listener.

Store the function reference:

```javascript
class ConfirmButtonView {
  constructor(button, controller) {
    this.button = button;
    this.controller = controller;
    this.handleClick = this.handleClick.bind(this);
  }

  mount() {
    this.button.addEventListener("click", this.handleClick);
  }

  handleClick() {
    this.controller.confirm();
  }

  dispose() {
    this.button.removeEventListener("click", this.handleClick);
  }
}
```

A convenient option in modern browsers is using `AbortController` as a listener scope:

```javascript
class OrderView {
  #listenerScope = null;

  constructor(root, actions) {
    this.root = root;
    this.actions = actions;
  }

  mount() {
    if (this.#listenerScope) return;

    this.#listenerScope = new AbortController();
    this.root.addEventListener("click", event => {
      const button = event.target.closest("[data-action='confirm']");
      if (!button || !this.root.contains(button) || button.disabled) return;
      this.actions.confirm();
    }, { signal: this.#listenerScope.signal });
  }

  dispose() {
    this.#listenerScope?.abort();
    this.#listenerScope = null;
  }
}
```

Calling `abort()` removes all listeners registered with that signal. This works well when one View has multiple listeners sharing the same lifecycle. If the target browser or runtime does not support the `signal` option, store the listener function and remove it with `removeEventListener`.

### Event delegation and duplicate listeners

Instead of attaching listeners to hundreds of child elements, a View can attach one listener to a parent element and identify the originating element with `closest()`. This is called event delegation. It reduces listener count and keeps working when child elements re-render.

However, the listener on the parent element must still be removed when the View's lifecycle ends. Event delegation reduces registration count; it does not eliminate the need for cleanup.

## 6. Managing Other Resource Types

Each API has its own release mechanism. Record the cleanup action right where the resource is created or registered.

| Resource | How to Start | How to End |
|---|---|---|
| DOM event listener | `addEventListener()` | `removeEventListener()` or `AbortController.abort()` |
| Model subscription | `subscribe()` | Call unsubscribe function |
| Event emitter listener | `on()` / `addListener()` | `off()` / `removeListener()` |
| RxJS subscription | `observable.subscribe()` | `subscription.unsubscribe()` |
| `MutationObserver` | `observe()` | `disconnect()` |
| `ResizeObserver` | `observe()` | `unobserve()` or `disconnect()` |
| `IntersectionObserver` | `observe()` | `unobserve()` or `disconnect()` |
| Timeout / interval | `setTimeout()` / `setInterval()` | `clearTimeout()` / `clearInterval()` |
| In-flight fetch | `fetch(..., { signal })` | `AbortController.abort()` |
| WebSocket | `new WebSocket()` | Remove needed handlers and `close()` |
| EventSource | `new EventSource()` | `close()` |
| Readable stream | Read stream | `cancel()` and release reader lock when appropriate |
| File / database handle | Open resource | `close()` or `release()` |

Not every resource is released by clearing a callback. A WebSocket needs its connection closed; timers must be stopped; streams may need reading canceled and locks released. Use the exact method provided by the API.

## 7. Grouping Cleanups into a Scope

A component may create many registrations inside `mount()`. Remembering a separate variable for each and cleaning them up manually makes it easy to miss a resource. You can use a list of cleanup functions or a lifecycle manager object to group them together.

Example of a small cleanup scope:

```javascript
class CleanupScope {
  #cleanups = [];
  #disposed = false;

  add(cleanup) {
    if (this.#disposed) {
      cleanup();
      return () => {};
    }

    let active = true;
    const disposeOne = () => {
      if (!active) return;
      active = false;
      cleanup();
    };

    this.#cleanups.push(disposeOne);
    return disposeOne;
  }

  dispose() {
    if (this.#disposed) return;
    this.#disposed = true;

    const cleanups = this.#cleanups.splice(0).reverse();
    for (const cleanup of cleanups) {
      try {
        cleanup();
      } catch (error) {
        console.error("Cleanup failed", error);
      }
    }
  }
}
```

The scope invokes cleanups in reverse registration order. This helps when resources are created with dependencies: a resource created later often depends on one created earlier. Catching errors per cleanup ensures remaining resources are still released even if one cleanup fails.

Using the scope in a View:

```javascript
class DashboardView {
  #scope = null;

  mount(model) {
    if (this.#scope) return;

    this.#scope = new CleanupScope();

    const unsubscribe = model.subscribe(state => this.render(state));
    this.#scope.add(unsubscribe);

    const observer = new ResizeObserver(entries => {
      this.updateLayout(entries[0].contentRect);
    });
    observer.observe(this.root);
    this.#scope.add(() => observer.disconnect());

    const timerId = setInterval(() => this.refreshClock(), 1000);
    this.#scope.add(() => clearInterval(timerId));
  }

  dispose() {
    this.#scope?.dispose();
    this.#scope = null;
  }
}
```

This example illustrates grouping cleanups that share the same lifecycle. In real applications, create timers or observers only when the UI truly needs them; do not create an interval to refresh data without a clear requirement.

## 8. Aborting Async Requests and Preventing Stale Results from Updating the View

A request may start while a View is open and finish after the user has navigated elsewhere. If the callback still updates the old View, the app may throw errors or overwrite the new screen's state.

With the Fetch API, `AbortController` lets you ask the browser to stop waiting for the result:

```javascript
class SearchController {
  #request = null;
  #disposed = false;

  constructor(api, view) {
    this.api = api;
    this.view = view;
  }

  async search(query) {
    if (this.#disposed) return;
    this.#request?.abort();

    const request = new AbortController();
    this.#request = request;
    this.view.showLoading();

    try {
      const results = await this.api.search(query, {
        signal: request.signal
      });

      if (request.signal.aborted || this.#request !== request) return;
      this.view.showResults(results);
    } catch (error) {
      if (error.name !== "AbortError" && this.#request === request) {
        this.view.showError("Unable to load search results");
      }
    } finally {
      if (this.#request === request) {
        this.#request = null;
        this.view.hideLoading();
      }
    }
  }

  dispose() {
    if (this.#disposed) return;
    this.#disposed = true;
    this.#request?.abort();
    this.#request = null;
  }
}
```

Comparing the reference `this.#request !== request` skips results from an old request once a new search has begun. This prevents out-of-order results from making the View display stale data.

**Note:** `AbortController.abort()` cancels waiting for or reading the response in the browser when the API supports `signal`. It does not guarantee the server has not received the request or has rolled back a business operation. If a state-changing request already reached the server, the server may still execute and commit it. Therefore, critical operations need idempotency rules, state checks, and proper outcome confirmation mechanisms.

## 9. Lifecycle Management in Server-Side Apps and Shared Resources

In server-side MVC applications, each HTTP request usually has a short lifecycle: the request is received, the Controller processes it, a response is produced, and the request ends. Resources tied to a request should be released when processing completes.

For Java resources implementing `AutoCloseable`, use try-with-resources to guarantee closing even on exceptions:

```java
try (InputStream input = fileStorage.open(fileId)) {
    return input.readAllBytes();
}
```

For Spring beans with application lifecycle scope, use `@PreDestroy` to close bean-owned subscriptions or background resources:

```java
@Component
public class NotificationBridge {
    private final Subscription subscription;

    public NotificationBridge(NotificationBus bus) {
        this.subscription = bus.subscribe(this::onNotification);
    }

    private void onNotification(Notification event) {
        // Handle shared application-level notification.
    }

    @PreDestroy
    public void shutdown() {
        subscription.unsubscribe();
    }
}
```

The example above assumes `NotificationBus.subscribe()` returns a `Subscription` with an `unsubscribe()` method. With other libraries, type and method names may differ.

Do not register per-request listeners on a singleton bean while retaining callbacks that reference the request, session, or View. Singletons outlive requests; without proper listener removal, old request data can remain pinned in memory or callbacks can execute in the wrong context. Shared resources should be managed at application scope; screen- or request-specific resources should be managed in their corresponding scopes.

## 10. Avoiding Common Mistakes

| Mistake | Cause | Prevention |
|---|---|---|
| Listeners registered multiple times | `mount()` called repeatedly without guards or cleanup | Make `mount()` idempotent or create a new instance per lifecycle |
| Old View keeps receiving changes | Forgot to unsubscribe from Model or event bus | Retain disposer and call it in `dispose()` |
| Listener cannot be removed | Created a new callback function when calling `removeEventListener()` | Store function reference or use `AbortSignal` |
| Timer runs after screen closes | Forgot `clearInterval()` / `clearTimeout()` | Record timer ID and register cleanup in scope |
| Old request overwrites new results | Did not abort old request or check active request | Abort old requests and discard stale results |
| Closing shared resource prematurely | Consumer confused ownership | Distinguish owner from borrower; only owner closes resource |
| First failing cleanup stops later cleanups | Loop aborted when one cleanup throws | Isolate errors per cleanup and keep releasing |
| Singleton retains references to View or request | Registered short-lived callback on long-lived emitter | Unsubscribe when the short-lived scope ends |
| Callback runs after dispose | Async work was queued before cleanup | Check disposed flag or lifecycle token before updating |

### Cleanup should be safe to call multiple times

A good `dispose()` function is usually idempotent: calling it the first time releases resources, and subsequent calls produce no errors or side effects. This helps because multiple navigation paths might simultaneously ask to close a component.

Example:

```javascript
class PollingController {
  #timerId = null;

  start() {
    if (this.#timerId !== null) return;
    this.#timerId = setInterval(() => this.refresh(), 5000);
  }

  dispose() {
    if (this.#timerId === null) return;
    clearInterval(this.#timerId);
    this.#timerId = null;
  }
}
```

Idempotency makes lifecycles predictable and makes multi-level cleanup safer.

## 11. Testing Subscriptions and Cleanup

Tests must verify behavior both while the component is active and after it has been disposed.

| Scenario | What to Verify |
|---|---|
| First mount | Listeners and subscriptions are registered exactly once |
| Model changes while View is open | View receives new snapshot and renders properly |
| Dispose View | DOM listeners and subscriptions are no longer active |
| Model keeps changing after dispose | Old View is not invoked again |
| Repeated mount/dispose | Listener count does not grow per cycle |
| Request in flight during dispose | Request is aborted or late result is ignored |
| One cleanup throws an error | Remaining cleanups still execute |
| Two components share a Model | Disposing one component does not break the remaining one |

Example test for a subscription:

```javascript
it("does not notify a listener after unsubscribe", () => {
  const model = new OrderModel({ status: "DRAFT" });
  const received = [];
  const unsubscribe = model.subscribe(state => received.push(state.status));

  model.update({ status: "CONFIRMED" });
  unsubscribe();
  model.update({ status: "CANCELLED" });

  expect(received).toEqual(["DRAFT", "CONFIRMED"]);
});
```

The test above focuses on the Model's subscribe/unsubscribe contract. View tests can use a simulated DOM or UI testing tools to verify buttons no longer trigger the Controller after the View has been disposed.

## 12. Lifecycle Management Checklist

- Does every listener, subscription, observer, timer, or request have a clear owner?
- Does the registration site save the handle to unsubscribe or release?
- Does `mount()` avoid duplicate registration if invoked again?
- Is `dispose()` idempotent and does it release every resource owned by the component?
- Do callbacks check lifecycle state before updating the UI?
- Can async requests be aborted or ignored if their results are stale?
- Are shared resources distinguished from View/Controller-owned resources?
- Does cleanup continue running if one release action fails?
- Are behaviors tested both before and after dispose, including when the Model remains active?

## Conclusion

In interactive MVC, subscriptions let Views and Controllers react to events and state changes. Every subscription and resource must belong to a concrete lifecycle, with an explicit owner and corresponding release mechanism. When a component is removed from the UI or its scope ends, cancel subscriptions, remove listeners, stop timers, close connections, and handle in-flight requests. Clean cleanup prevents duplicate listeners, stale callbacks, memory leaks, and incorrect behavior after the UI has closed.
