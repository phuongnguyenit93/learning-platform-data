# Characteristics of MVC in Long-Lived Interactive UIs

A traditional web page typically sends a request to the server and receives a new HTML page in return. After each navigation, the browser loads the page and the user continues interacting. With a long-lived interactive UI, the page or screen can remain mounted throughout a session: the user filters a list, opens details, edits data, receives notifications, and switches between areas without reloading the entire page.

For example, on a task management screen, the user can search in real time, mark a task as completed, open an edit dialog, and then return to the list. The interface needs to respond immediately to each action, synchronize data with the server, and maintain a valid state for as long as the screen is active.

The **Model–View–Controller (MVC)** pattern still helps separate state, presentation, and interaction handling in this kind of interface. The difference is that the processing flow happens repeatedly within the lifecycle of the same screen. The View is usually updated partially; the Controller receives continuous events; the Model holds the currently displayed state and coordinates synchronization with server-side data.

## 1. What Is a Long-Lived Interactive UI?

In this lesson, “long-lived” describes an interface initialized once and persisting across many interaction turns, such as a Single Page Application (SPA) screen, an admin dashboard, or a desktop UI. It does not mean an HTTP request that runs forever or a server task that never finishes.

A long-lived interface typically has the following characteristics:

- **Continuous stream of events:** button clicks, text input, filter selection, drag-and-drop, switching tabs, or opening dialogs.
- **Partial updates:** only the list, badge, form, or notification area that needs to change is re-rendered.
- **State persisting across operations:** filters, current selection, loaded data, and editing state can be kept in UI memory.
- **Asynchronous processing:** data is loaded or saved via HTTP requests, WebSockets, or another event source while the user can still interact.
- **Explicit lifecycle:** the screen is mounted, active, possibly temporarily hidden, switched to another route, and then unmounted; listeners and subscriptions must be managed accordingly.

Comparison of the two interaction styles:

| Aspect | Request-Rendered Page | Long-Lived Interactive UI |
|---|---|---|
| Processing cadence | A request usually leads to one page response | One screen handles many events throughout its lifecycle |
| UI updates | Usually replaces the entire document | Usually updates the relevant region or component |
| Client-side state | Mostly lives in URL, form, or server-side session | Also includes state in UI memory or a store |
| Server communication | Usually tied to page navigation | Can use fetch/XHR, WebSocket, or other async mechanisms |
| Key concerns | Navigation, validation, and PRG | State synchronization, out-of-order requests, listener lifecycle, and concurrent updates |

Both styles can coexist in the same application. A server-rendered page can still use JavaScript for partial updates; an SPA can still navigate URLs and reload the page when needed.

## 2. The Three MVC Roles in an Interactive Screen

### Model: holding meaningful state and data

The Model represents the data and state that the UI needs to work with. In an interactive UI, the Model often holds both domain data loaded from the server and temporary presentation state.

For example, a task screen might hold:

- The list of tasks and each task's details.
- Search filter, selected status, and current page.
- Data loading status, errors, and notifications.
- List of IDs currently being saved or processed.
- Unsubmitted form data and editing state.

The Model can expose operations such as replacing the list, updating a task, setting loading status, or registering observers. The Model should not depend on the DOM, CSS selectors, or details of a specific template.

In larger designs, **Domain Model** should be distinguished from **UI state**. The Domain Model expresses business meaning and rules; UI state stores temporary states such as the active tab, search keyword, or visible spinner. They may live inside the same small store, but UI state must not be confused with business data confirmed by the server.

### View: displaying state and emitting events

The View renders the current state into the UI and provides controls for the user. When the user types a keyword or clicks a button, the View emits events for the Controller to handle.

The View should focus on:

- Displaying data and states such as loading, empty, success, and error.
- Binding controls to clearly named actions.
- Providing visual feedback and accessibility.
- Re-rendering the necessary parts when state changes.

The View should not decide on its own whether an operation is valid according to business rules or whether the user is authorized to perform it. It may disable a button while a request is running to prevent duplicate clicks, but the server must still verify permissions and state.

### Controller: handling events and coordinating actions

The Controller receives events from the View, reads the necessary data, calls the Model or Application Service, and decides what response comes next. In a long-lived UI, the Controller usually exists throughout the screen lifecycle and handles many different events.

The Controller can:

- Handle search, filter selection, pagination, and opening details.
- Validate input on the UI side for early feedback.
- Call APIs to load, create, update, or delete data.
- Manage pending state, errors, and results of asynchronous operations.
- Coordinate navigation, leave-page confirmation, or state synchronization after the server returns a result.

The Controller should not contain markup, scattered DOM manipulation, or the entirety of business rules. It coordinates events; the Model or business layer is responsible for protecting valid state.

```mermaid
flowchart LR
    U[User] --> V[View]
    V -->|Events| C[Controller]
    C -->|Commands / queries| M[Model]
    M -->|State changed| V
    C -->|HTTP request| S[Server API]
    S -->|Result / error| C
    C -->|Update Model| M
```

The diagram illustrates an event-driven MVC variant. In some implementations, the Model actively notifies the View via observers or subscriptions. In another variant, the Controller instructs the View to re-render after updating the Model. There is no single notification mechanism mandated for all MVC; what matters is that the state change flow is traceable and testable.

## 3. Lifecycle of an Interactive Screen

A long-lived screen goes through multiple phases. Without defining the lifecycle, an application easily registers listeners multiple times, holds stale data, or continues updating a View that has already been removed from the UI.

```mermaid
stateDiagram-v2
    [*] --> Created
    Created --> Mounted: Attach View and register events
    Mounted --> Active: Load initial data
    Active --> Active: Receive events and update state
    Active --> Suspended: Temporarily hide or switch area
    Suspended --> Active: Return to screen
    Active --> Disposed: Leave screen
    Suspended --> Disposed: Destroy screen
    Disposed --> [*]: Release listeners and resources
```

Common phases:

1. **Creation:** create the Model, Controller, and View; establish initial state.
2. **Mount:** attach the View to the DOM or display container; register event listeners and subscriptions.
3. **Data loading:** the Controller calls an API or queries the Model to fetch initial data.
4. **Active:** the user generates events; the Controller handles them; the Model changes; the View reflects the new state.
5. **Suspended or hidden:** the screen may retain state so the user can return, depending on application policy.
6. **Unmount / dispose:** cancel subscriptions, event listeners, timers, and requests that are no longer needed; release resources.

Not every framework uses the names `mount` or `dispose`, but the responsibility of lifecycle management still exists. A component removed from the UI should not keep updating the DOM or holding references that prevent memory from being freed.

## 4. Classifying State in Long-Lived UIs

Separating types of state helps determine which data is persisted long-term, which can be restored, and which must be fetched again from the server.

| State Type | Examples | Typical Location or Management |
|---|---|---|
| Domain state | Task title, assignee, task status | The server is the authoritative source; the client holds a copy/cache |
| UI state | Active tab, selected filter, open/closed panel | Screen Model or store |
| Form state | Unsaved input, local validation errors, focused field | Form model or component-local state |
| Request state | Loading, saving, network error, pending requests | Controller coordinating with Model/store |
| Navigation state | Route, resource ID, shareable filters | URL/history and router |
| Session state | Current user, authenticated permissions, session info | Server-side and client-side authentication mechanisms per security design |

Not every piece of state belongs in a global store. State used only inside a form can live right in the form component. Filters that need to be preserved across page transitions can live in the route or a screen-level store. Sensitive data must not be stored arbitrarily in the URL or client-side memory.

A useful principle is to identify the **authoritative source** for each piece of data. For example, a task's completion status is confirmed by the server; the active tab is merely a presentation choice by the user. The client may predict the outcome for a fast-responding UI, but it must handle cases where the server rejects or returns a different state.

## 5. Example: Task List Screen

Suppose a screen has a task list, a search box, and a **Complete** button. When the screen opens, the application loads data. When typing a keyword, the list is filtered. When clicking Complete, the UI shows a processing state, sends a request to the server, and then updates the data according to the result.

### Model holding state and notifying changes

Abbreviated JavaScript example:

```javascript
class TaskModel {
    #state = {
        tasks: [],
        loadStatus: "idle",
        error: null,
        pendingTaskIds: new Set()
    };

    #listeners = new Set();

    getSnapshot() {
        return {
            ...this.#state,
            tasks: [...this.#state.tasks],
            pendingTaskIds: new Set(this.#state.pendingTaskIds)
        };
    }

    subscribe(listener) {
        this.#listeners.add(listener);
        return () => this.#listeners.delete(listener);
    }

    #update(changes) {
        this.#state = { ...this.#state, ...changes };
        const snapshot = this.getSnapshot();
        for (const listener of this.#listeners) {
            listener(snapshot);
        }
    }

    setLoadStatus(loadStatus) {
        this.#update({ loadStatus });
    }

    setError(error) {
        this.#update({ error });
    }

    setTasks(tasks) {
        this.#update({ tasks, error: null });
    }

    replaceTask(updatedTask) {
        const tasks = this.#state.tasks.map(task =>
            task.id === updatedTask.id ? updatedTask : task
        );
        this.#update({ tasks });
    }

    isPending(taskId) {
        return this.#state.pendingTaskIds.has(String(taskId));
    }

    setPending(taskId, pending) {
        const pendingTaskIds = new Set(this.#state.pendingTaskIds);
        if (pending) pendingTaskIds.add(String(taskId));
        else pendingTaskIds.delete(String(taskId));
        this.#update({ pendingTaskIds });
    }
}
```

`TaskModel` holds state in memory and notifies listeners after each update. `getSnapshot()` returns copies of collections so the View does not accidentally mutate internal state directly. This is a simple observer implementation; an application can use a store or reactive library instead of hand-written code.

### Controller handling events and asynchronous requests

The Controller calls the API, sets pending state, and updates the Model when the result arrives:

```javascript
class TaskController {
    constructor(model, taskApi) {
        this.model = model;
        this.taskApi = taskApi;
    }

    async loadTasks() {
        this.model.setLoadStatus("loading");
        this.model.setError(null);

        try {
            const tasks = await this.taskApi.list();
            this.model.setTasks(tasks);
            this.model.setLoadStatus(tasks.length ? "success" : "empty");
        } catch (error) {
            this.model.setError("Unable to load task list.");
            this.model.setLoadStatus("error");
        }
    }

    async completeTask(taskId) {
        if (this.model.isPending(taskId)) return;

        this.model.setPending(taskId, true);
        this.model.setError(null);

        try {
            const updatedTask = await this.taskApi.complete(taskId);
            this.model.replaceTask(updatedTask);
        } catch (error) {
            this.model.setError("Unable to complete task. Please try again.");
        } finally {
            this.model.setPending(taskId, false);
        }
    }
}
```

The Controller does not modify the DOM itself. It mutates the Model so the View receives notifications and re-renders. When a request fails, the Model preserves previous data and provides an error for the View to display. This example waits for server confirmation before updating the task status; the pending state only indicates that the operation is in flight.

### View displaying state and forwarding events to the Controller

The View can register one listener when mounted and use event delegation to handle buttons recreated during rendering:

Minimal markup used by `TaskView`:

```html
<section id="task-screen">
    <p data-error role="alert"></p>
    <section data-task-list aria-label="Task list"></section>
</section>
```

```javascript
class TaskView {
    constructor(root, model, controller) {
        this.root = root;
        this.model = model;
        this.controller = controller;
        this.handleClick = this.handleClick.bind(this);
    }

    mount() {
        this.unsubscribe = this.model.subscribe(state => this.render(state));
        this.root.addEventListener("click", this.handleClick);
        this.render(this.model.getSnapshot());
        void this.controller.loadTasks();
    }

    handleClick(event) {
        const button = event.target.closest("[data-action='complete']");
        if (!button || !this.root.contains(button)) return;
        void this.controller.completeTask(button.dataset.taskId);
    }

    render(state) {
        const list = this.root.querySelector("[data-task-list]");
        list.replaceChildren();

        for (const task of state.tasks) {
            const item = document.createElement("article");
            const title = document.createElement("h2");
            title.textContent = task.title;

            const button = document.createElement("button");
            button.type = "button";
            button.dataset.action = "complete";
            button.dataset.taskId = String(task.id);
            button.textContent = state.pendingTaskIds.has(String(task.id))
                ? "Saving..."
                : "Complete";
            button.disabled = state.pendingTaskIds.has(String(task.id));

            item.append(title, button);
            list.append(item);
        }

        const error = this.root.querySelector("[data-error]");
        error.textContent = state.error ?? "";
    }

    unmount() {
        this.unsubscribe?.();
        this.root.removeEventListener("click", this.handleClick);
    }
}
```

The example focuses on the MVC flow, so it omits displaying loading, empty, and success messages. `textContent` is used to insert data into the DOM as text; user data should not be concatenated into raw HTML. In real applications, DOM regions that do not need updating should be preserved to avoid losing focus, cursor position, or internal component state.

`mount()` registers the listener and subscription exactly once for the View's lifecycle. `unmount()` removes both. If the screen also has timers, WebSockets, or running requests, they must be released in the same cleanup step.

## 6. Asynchronous Updates and Response Ordering

In an interactive UI, requests can complete in a different order from the order the user sent them. For example, the user types `ma`, then quickly types `may`. The second search request may return before the first request. If the application applies the older result last, the list will display results that no longer match the current keyword.

This is a client-side **race condition**. It can be solved using request sequence numbers or canceling the older request:

```javascript
class TaskSearchController {
    constructor(taskApi, model) {
        this.taskApi = taskApi;
        this.model = model;
        this.searchVersion = 0;
        this.activeRequest = null;
    }

    async search(query) {
        const version = ++this.searchVersion;
        this.activeRequest?.abort();

        const request = new AbortController();
        this.activeRequest = request;
        this.model.setLoadStatus("loading");

        try {
            const tasks = await this.taskApi.search(query, {
                signal: request.signal
            });

            if (version !== this.searchVersion) return;
            this.model.setTasks(tasks);
            this.model.setLoadStatus(tasks.length ? "success" : "empty");
        } catch (error) {
            if (error.name === "AbortError") return;
            if (version !== this.searchVersion) return;
            this.model.setError("Search failed.");
            this.model.setLoadStatus("error");
        }
    }
}
```

The version number ensures that only the result of the latest search is applied. `AbortController` asks the browser to cancel the old request; canceling on the client does not guarantee the server has stopped processing if the request already reached the server. Therefore, for operations that mutate data, business rules and server-side controls are still necessary.

For search-as-you-type, **debounce** can be added to send requests only after the user pauses typing briefly. Debounce reduces the number of requests, while version checking or request cancellation solves out-of-order responses; the two techniques serve different purposes.

## 7. Synchronizing State Between Client and Server

Long-lived UIs often keep a copy of data on the client for fast responsiveness. This copy can become stale because another user updated it, a previous request failed, or the network disconnected.

A basic synchronization flow:

1. The client sends a command or query to the API.
2. The server authenticates, checks permissions, and executes business rules.
3. The server returns new data or a structured error.
4. The Controller updates the client-side Model according to the result.
5. The View renders the new state and appropriate notifications.

The server remains the authoritative source for persisted business data. The client must not treat a local change as succeeded merely because the View already displayed the new state.

### Wait for confirmation before updating

The `completeTask` example earlier holds the task status until the API returns a result. This approach is simple and suitable when an operation does not require an instant-feedback feel. A pending state can be shown on the button so the user knows the request is running.

### Optimistic UI

For simple operations, the application can update the UI immediately before server confirmation. This is an **optimistic update**. If the server accepts it, the client reconciles with the latest response. If the server rejects it, the client rolls back to the previous state or reloads authoritative data.

The process needs to:

- Save enough pre-change state to allow rollback.
- Mark the operation as pending and prevent unintended duplicate submissions.
- Apply the server response to synchronize the final data.
- On error, restore the state and display an actionable message.
- If multiple changes happen concurrently, avoid letting one rollback overwrite the result of a newer operation.

Optimistic UI should not be used for every operation. Payments, permission assignments, deleting critical data, or actions with hard-to-reverse effects usually require explicit confirmation and more cautious handling.

### Conflicts from concurrent updates by multiple users

Two users can open the same task and edit it almost simultaneously. Client A updates first; client B sends an outdated version afterward. If the server overwrites without checking versions, A's changes can be lost.

A common approach is optimistic locking. The server stores a version field; the client sends the version it currently holds; the server only updates if the version still matches. If newer changes exist, the server returns a conflict such as `409 Conflict` or a status defined by the API contract. The client-side Controller can prompt a data reload and let the user decide how to proceed.

## 8. Navigation in Long-Lived UIs

An interface that does not reload the full page still needs clear navigation. A client-side router can map URLs to screens or display states. The URL should reflect the parts of state that users need to bookmark, share, or restore on refresh, such as resource IDs, filters, and current page.

Not all state needs to be written into the URL. Whether a dialog is open, which field is focused, or unsaved content usually belongs only inside the screen. Choose where to store state based on its lifecycle and restoration needs.

When switching routes:

- Determine which state to keep, which to reload, and which to clear.
- Cancel or ignore responses from requests belonging to the old screen when they are no longer relevant.
- Remove listeners and subscriptions of the old View.
- Verify access permissions on the server for the new route's resources.
- Support Back/Forward buttons and directly loadable URLs.

## 9. Event Lifecycle and Avoiding Resource Leaks

A long-running screen can create many listeners, timers, and subscriptions. If every re-render registers an additional listener without removing the old one, a single button click can trigger multiple handlers. If a component has unmounted but its subscription remains alive, the Model still holds a reference to the View and can cause a memory leak.

Principles to apply:

- Register listeners at one clear point in the lifecycle, not repeatedly on every render.
- Use event delegation when lists of elements change frequently.
- Store the unsubscribe function and call it when the View is removed from the screen.
- Cancel timers, intervals, observers, WebSocket subscriptions, or requests that are no longer needed.
- Do not update the DOM after the component has been disposed.
- Avoid creating global subscriptions for data needed only on a single screen.

For asynchronous requests, unmounting does not necessarily stop the server from processing. The client can abort the request or mark the result as no longer permitted to update the old screen's Model.

## 10. Performance and Responsiveness

Long-lived UIs can update very frequently. If every small change causes the entire UI tree to re-render, performance and user experience can degrade.

- Update only the affected UI region when it can be clearly identified.
- Scope state by usage area to prevent every component from receiving unnecessary notifications.
- Use debounce for per-keystroke search and throttle for high-frequency events like scroll or resize where appropriate.
- Paginate or virtualize large lists to avoid creating thousands of DOM elements at once.
- Clearly show loading, pending, and disabled states to prevent repeated user clicks.
- Avoid calling the API repeatedly for the same data; consider caching, validity lifetimes, and refresh mechanisms.
- Measure performance before optimizing to identify actual bottlenecks.

Do not optimize by dumping all state into one giant global variable. Structuring state by screen or data domain helps limit update scope and makes dependency flows easier to understand.

## 11. Accessibility in Continuous Interaction

When the UI updates without a full page reload, keyboard users and assistive technologies need to know what changed.

- Maintain a logical focus order when opening and closing dialogs; when closing a dialog, return focus to the control that opened it.
- Buttons and links must have understandable names and be keyboard-activatable.
- Use appropriate notification regions such as `aria-live` or `role="status"` for dynamically updated results.
- When a form has errors, associate messages with the corresponding fields and move focus to the location needing correction when appropriate.
- Do not use color or animation as the sole indicator of state.
- Respect reduced-motion preferences and avoid noisy continuous announcements.

Accessibility should be designed into shared components so every screen using them receives consistent behavior.

## 12. Testing Interactive MVC

Long-lived UIs must be tested at multiple levels because bugs can appear in the Model, Controller, View, or when parts coordinate asynchronously.

| Test Level | What to Verify | Examples |
|---|---|---|
| Model unit test | State and update rules | Replace task by ID; pending is added then removed; errors are stored properly |
| Controller test | Events trigger the right actions and APIs | Clicking Complete calls the right endpoint; API error updates error state |
| View test | State is reflected accurately and events are emitted properly | Button is disabled when pending; click emits command with right ID |
| Integration test | Model, Controller, View, and API coordinate properly | Load list, complete task, and display server result |
| Browser / E2E test | Behavior in a real browser | Rapid consecutive searches, Back/Forward, refresh, network loss and recovery |

Scenarios worth testing include:

1. Two search requests return out of order; only the latest result is displayed.
2. User clicks a button multiple times; the operation is not sent repeatedly by mistake.
3. API rejects the operation; the UI does not retain a false success state.
4. Screen unmounts while a request is in flight; stale response does not update another screen.
5. Another user updates the same resource; client handles conflict and reloads data.
6. Listeners are not registered repeatedly across multiple mount/unmount cycles.
7. Focus and announcements remain sensible when the list updates.

## 13. Common Design Mistakes

| Mistake | Consequence | How to Improve |
|---|---|---|
| View updates multiple local copies of data | UI regions display inconsistent state | Use Model/store as shared state source for the appropriate scope |
| Controller manipulates DOM everywhere | Event logic and presentation become tangled | Let the View render from state; Controller coordinates actions |
| Putting all state in a global store | Broad dependencies and unclear lifecycles | Split state by domain, route, or component |
| Ignoring stale requests | Old results overwrite new results | Use request version, cancellation, or reconciliation |
| Treating client state as persisted data | UI may report success even when server rejects | Distinguish optimistic state from server-confirmed state |
| Failing to clean up listeners and subscriptions | Events fire multiple times, memory leaks | Manage mount/unmount and unsubscribe |
| Updating the entire DOM after every event | Lost focus, slow performance, wasted resources | Limit render scope and preserve control state |
| Testing only the happy path | Network errors, conflicts, and lifecycle bugs go undetected | Test request ordering, errors, unmount, and retry |

## 14. How to Design an Interactive MVC Flow

When building a new screen, answer the following questions in order:

1. Which data does the screen need to display, and where is the authoritative source for that data?
2. Which pieces of state are business data, UI state, form state, or request state?
3. Which events can the user generate, and how should the Controller handle them?
4. On which actions does the Model change, and how does the View learn about the new state?
5. How can asynchronous requests return out of order or fail?
6. If the user leaves the screen while a request is running, what needs to be canceled or ignored?
7. When the server returns a conflict, will the client roll back, reload, or ask the user to decide?
8. Where are listeners, subscriptions, and timers released?
9. Can the Model, Controller, View, and full browser flow be tested independently?

MVC in long-lived interactive UIs still separates Model, View, and Controller, but requires greater attention to client-side state, continuous events, asynchronous requests, and screen lifecycles. The Model holds structured state; the View reflects state and emits events; the Controller coordinates actions and synchronizes with the server. When the authoritative data source, response ordering, lifecycle, and responsibilities of each part are clearly defined, the interface can respond quickly while keeping data consistent and maintainable.
