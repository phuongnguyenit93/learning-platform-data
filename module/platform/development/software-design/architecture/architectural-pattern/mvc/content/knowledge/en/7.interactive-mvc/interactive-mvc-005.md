# Handling Keyboard, Mouse, and Selection Events

In interactive MVC, the View not only displays data but also receives user actions. Users press keys, click the mouse, select an item, change an input field, or submit a form. Each action can emit an event that the Controller receives, interprets as an application operation, and forwards to the Model. After state changes, the View displays the updated result.

This processing flow creates a clean boundary between interaction and business logic: the View emits events, the Controller coordinates, and the Model manages state and rules. In web applications, the browser provides the DOM event system for keyboard, mouse, pointer, form, and selection interactions. Using the right events and semantic HTML controls makes the application easy to use with a mouse, keyboard, touch devices, and assistive technologies.

This lesson belongs to the **MODEL_VIEW_CONTROLLER** module, where learners trace request flows, design data contracts, handle forms, errors, security, and test MVC in web applications. The content focuses on how UI events become Controller actions and update display state.

## 1. How Events Flow Through MVC

An event is a notification that something occurred: the user clicked a button, changed a value, pressed a key, selected an option, or submitted a form. In the browser, the `Event` object contains information about the event and the element that originated it.

An interactive MVC flow typically includes these steps:

1. The user performs an action on the View.
2. The browser emits a DOM event.
3. A listener in the Controller receives the event.
4. The Controller reads the necessary data, checks UI context, and translates it into a command or operation.
5. The Model updates state or executes application rules.
6. The View reads the new state and updates the rendered output.

~~~mermaid
flowchart TD
    U["User presses key, clicks mouse, or selects item"] --> V["View / DOM emits event"]
    V --> C["Controller receives and interprets event"]
    C --> M["Model processes command and rules"]
    M --> S["Application state changes"]
    S --> R["View re-renders data"]
    R --> U2["User sees the result"]
~~~

For example, the user marks a task as completed. The checkbox in the View emits a `change` event. The Controller reads the task ID and checkbox state, then asks the Model to update the status. The View displays the completed task.

In server-side MVC, an action may further produce an HTTP request sent to a Controller on the server. The server-side Controller invokes an application service and the Model, then returns HTML or JSON. Thus, a web application can have two interaction boundaries: a browser-side Controller handling immediate UI feedback, and a server-side Controller handling HTTP requests. Do not confuse DOM events with business events persisted or broadcast in the system.

### 1.1. Event, handler, and listener

- **Event** is the object describing what just occurred.
- **Event listener** is a function registered to receive a type of event on an element.
- **Event handler** is the code handling the event; in practice, the terms listener and handler are sometimes used interchangeably.
- **Event target** is the element where the event originated.
- **Current target** is the element on which the listener is registered and currently being invoked.

Listeners can be registered with `addEventListener`:

~~~javascript
const saveButton = document.querySelector("#save-button");

saveButton.addEventListener("click", (event) => {
    console.log("User activated the save button");
});
~~~

This approach separates handling code from HTML structure and allows registering multiple listeners. When a listener is no longer needed, it can be removed with `removeEventListener` using the same function reference and matching options.

Register listeners after DOM elements exist, such as using a script with the `defer` attribute or waiting for `DOMContentLoaded`. Calling `addEventListener` immediately if `querySelector` returns `null` will throw an error.

## 2. DOM Event Lifecycle and Propagation

A DOM event can pass through three phases:

1. **Capturing:** the event travels down from `document` through child elements toward the target element.
2. **Target:** the event reaches the originating element.
3. **Bubbling:** the event propagates back up from the target element through parent elements, if the event type supports bubbling.

~~~mermaid
flowchart TD
    A["document"] --> B["main"]
    B --> C["form"]
    C --> D["button: event target"]
    D --> C2["form: bubbling"]
    C2 --> B2["main: bubbling"]
    B2 --> A2["document: bubbling"]
~~~

By default, `addEventListener` registers listeners in the bubbling phase. Pass the `capture` option to receive events during the capturing phase:

~~~javascript
document.addEventListener("click", handleClick, { capture: true });
~~~

### 2.1. Distinguishing preventDefault and stopPropagation

Two methods are frequently confused:

- **preventDefault()** prevents the browser's default action, if the event is cancelable and not restricted by a passive listener.
- **stopPropagation()** stops the event from continuing to propagate to other elements.

For example, when handling form submission with JavaScript without wanting the browser to reload the page, call `preventDefault()`. Doing so does not stop other listeners from receiving the event.

Do not call `stopPropagation()` out of habit. Blocking bubbling can break parent component behavior, event delegation, or UI libraries. Stop propagation only when the interaction contract genuinely requires it.

### 2.2. Event delegation

Instead of registering a listener on every child element, register one listener on a parent element and rely on bubbling to identify the interacted element. This approach is called event delegation.

~~~javascript
const taskList = document.querySelector("#task-list");

taskList.addEventListener("click", (event) => {
    const button = event.target.closest("button[data-action]");

    if (!button || !taskList.contains(button)) {
        return;
    }

    if (button.dataset.action === "delete") {
        taskController.deleteTask(button.dataset.taskId);
    }
});
~~~

Event delegation is useful when a list is rendered dynamically or contains many similar buttons. When a new element is added to the list, the parent listener still receives its events without re-registration.

Not all events bubble. For non-bubbling events, choose an appropriate listener, use capture when needed, or handle directly on the target element. Check the characteristics of each event type rather than assuming all events propagate like `click`.

## 3. Handling Keyboard Events

Keyboard events let users enter text, activate controls, move between regions, and use shortcuts. Common events include:

| Event | Meaning | Use Case |
|---|---|---|
| `keydown` | Key begins being pressed | Keyboard shortcuts, game controls, custom navigation |
| `keyup` | Key is released | Ending a key-hold interaction |
| `input` | Input element value changed | Live search, validation while typing |
| `beforeinput` | Browser is about to change input content | Editors needing fine control over edit operations |
| `compositionstart` / `compositionend` | Start/end of IME text composition | Handling Vietnamese, Japanese, or Chinese input |

The `keypress` event is deprecated; new applications should use `keydown`, `keyup`, and appropriate input events.

### 3.1. key and code are different

The `KeyboardEvent` object provides two important properties:

- **key** describes the character or key meaning according to keyboard layout and modifier state. Examples: `Enter`, `Escape`, `ArrowDown`, or a character.
- **code** describes the physical key position on the keyboard, such as `KeyW` or `Space`.

For shortcuts based on the character the user sees, usually use `key`. For controls tied to physical layout like games, `code` can be more appropriate.

~~~javascript
document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
        closeDialog();
    }

    if (event.key === "ArrowDown") {
        moveSelectionDown();
    }
});
~~~

When handling shortcuts, consider modifiers such as `ctrlKey`, `shiftKey`, `altKey`, and `metaKey`. On macOS, `metaKey` usually corresponds to the Command key; on many other operating systems, `ctrlKey` is commonly used.

### 3.2. Do not hijack normal typing keys

A global listener can accidentally intercept keys the user needs to type into an `input`, `textarea`, or `contenteditable` region. Before handling a shortcut, check the currently focused element and exclude editing contexts.

~~~javascript
document.addEventListener("keydown", (event) => {
    if (event.isComposing || event.repeat) {
        return;
    }

    const target = event.target;
    const isEditing =
        target instanceof HTMLInputElement ||
        target instanceof HTMLTextAreaElement ||
        target instanceof HTMLSelectElement ||
        target.isContentEditable;

    if (isEditing) {
        return;
    }

    if ((event.ctrlKey || event.metaKey) &&
        event.key.toLowerCase() === "k") {
        event.preventDefault();
        document.querySelector("#search-input").focus();
    }
});
~~~

This is an example of a shortcut opening the search box. Only implement shortcuts when they add value and do not conflict with familiar browser or assistive technology commands.

### 3.3. Respect IME input

Users typing Vietnamese may use an input method editor (IME) that processes multiple intermediate keystrokes before producing the final character. During composition, sequences of `keydown` and `input` events may fire without representing a finalized character.

When handling keyboard shortcuts, check `event.isComposing` so IME keystrokes are not misinterpreted as application commands. For search fields, the `input` event is usually suitable for updating results on each change; if waiting until the user finishes composing a character sequence is needed, coordinate with `compositionend`.

### 3.4. Prefer built-in HTML keyboard behavior

Elements such as `button`, `input`, `select`, `textarea`, and links already have standard browser keyboard behavior. Users can press `Tab` to move focus, `Enter` to activate links or buttons, `Space` to activate buttons and toggle checkboxes, and arrow keys to navigate inside certain selection controls.

If you create a `div` and attach a click listener to simulate a button, the application must manually add `tabindex`, `role`, focus styles, and `Enter`/`Space` key handling. Using a real `button` is usually simpler and more accessible.

Do not globally intercept `Tab`, `Enter`, or `Space` across the page without a clear reason. Overriding default behaviors can break keyboard navigation.

## 4. Handling Mouse and Pointer Events

The mouse commonly generates `click`, `dblclick`, `mousedown`, `mouseup`, `mousemove`, `mouseenter`, `mouseleave`, and `contextmenu`. These events serve pointing and drag-and-drop interactions.

| Event | Meaning | Example |
|---|---|---|
| `click` | User activates an element | Open details, submit command |
| `dblclick` | Activated twice consecutively | Enter special edit mode |
| `mousedown` / `mouseup` | Mouse button pressed or released | Start/end drag operation |
| `mousemove` | Cursor moves | Track drawing or dragging area |
| `mouseenter` / `mouseleave` | Cursor enters/leaves element | Show secondary hints |
| `contextmenu` | User opens context menu | Custom application action menu |

### 4.1. Use click for activation actions

For action buttons, use the `click` event on a `button`. The browser activates buttons via mouse, keyboard, and many other input methods. Do not rely solely on `mousedown`, because a user may press down and drag outside before releasing; that behavior differs from a complete click.

~~~html
<button type="button" id="refresh-button">
    Refresh list
</button>
~~~

~~~javascript
document.querySelector("#refresh-button")
    .addEventListener("click", () => {
        taskController.refresh();
    });
~~~

### 4.2. Pointer Events for mouse, pen, and touch

Pointer Events provide a unified model for mice, styluses, and touchscreens. Commonly used events include `pointerdown`, `pointerup`, `pointermove`, `pointercancel`, `pointerenter`, and `pointerleave`.

When building drag-and-drop or drawing interactions, Pointer Events are usually preferable to writing separate mouse and touch branches. The `pointerType` property indicates whether the interaction source is `mouse`, `pen`, or `touch`.

~~~javascript
const drawingArea = document.querySelector("#drawing-area");

drawingArea.addEventListener("pointerdown", (event) => {
    drawingArea.setPointerCapture(event.pointerId);
    beginDrawing(event.clientX, event.clientY);
});

drawingArea.addEventListener("pointermove", (event) => {
    if (event.buttons === 0) {
        return;
    }

    continueDrawing(event.clientX, event.clientY);
});

drawingArea.addEventListener("pointerup", (event) => {
    finishDrawing();
    drawingArea.releasePointerCapture(event.pointerId);
});

drawingArea.addEventListener("pointercancel", () => {
    cancelDrawing();
});
~~~

The example only illustrates the interaction lifecycle. A real drawing application must manage dragging state, `pointerId`, multi-touch points, cancellation, and drawing bounds. Pointer capture allows an element to keep receiving pointer events even when the pointer moves outside its boundaries.

### 4.3. Do not rely on hover

Hover often does not exist or is inconvenient on touchscreens. Do not hide critical functionality behind `mouseenter` or require hovering to read essential instructions. Provide an alternative activation method via click, keyboard, or explicit controls.

If using hover to show a tooltip, the tooltip should also be accessible via keyboard focus and must not obscure content that needs to be read. For drag-and-drop operations, consider adding move-up/down buttons or keyboard reordering.

## 5. Handling Selection and Form Changes

Selection is a common web interaction: choosing an option, checking a checkbox, picking a radio button, selecting multiple items, or highlighting text. Proper HTML controls let the browser provide standard behavior and semantic information.

### 5.1. Distinguishing input and change

- The **input** event typically fires whenever an input control's value changes, suitable for live search or live preview.
- The **change** event fires when a change is committed according to the control type's rules. For `select` and `checkbox`, it usually fires right after selection changes; for text inputs, it usually fires when the value is committed, such as on blur.

Example updating a filter when the user selects a status:

~~~html
<label for="task-filter">Status</label>
<select id="task-filter" name="status">
    <option value="all">All</option>
    <option value="open">Incomplete</option>
    <option value="done">Completed</option>
</select>
~~~

~~~javascript
const filter = document.querySelector("#task-filter");

filter.addEventListener("change", (event) => {
    taskController.setFilter(event.target.value);
});
~~~

For a search field, `input` can be used to update results on every change:

~~~javascript
const searchInput = document.querySelector("#search-input");

searchInput.addEventListener("input", (event) => {
    taskController.search(event.target.value);
});
~~~

When searching large datasets or calling APIs, debounce the operation to avoid sending a request on every keystroke. Even with debounce, the server must still validate and limit queries.

### 5.2. Checkboxes and radio buttons have different semantics

A checkbox represents an independent toggleable option. Multiple checkboxes can be checked at once. A radio button represents mutually exclusive selection within the same group.

~~~html
<fieldset>
    <legend>Notification types</legend>

    <label>
        <input type="checkbox" name="notifications" value="email">
        Email
    </label>

    <label>
        <input type="checkbox" name="notifications" value="push">
        Push notifications
    </label>
</fieldset>

<fieldset>
    <legend>Priority</legend>

    <label>
        <input type="radio" name="priority" value="normal" checked>
        Normal
    </label>

    <label>
        <input type="radio" name="priority" value="high">
        High
    </label>
</fieldset>
~~~

When reading state, use the `checked` property of the checkbox or radio button. Do not rely on the `value` attribute to infer on/off state; `value` is the value submitted when the control is selected.

~~~javascript
const notificationInputs =
    document.querySelectorAll('input[name="notifications"]');

notificationInputs.forEach((input) => {
    input.addEventListener("change", () => {
        const selected = Array.from(notificationInputs)
            .filter((item) => item.checked)
            .map((item) => item.value);

        settingsController.setNotificationChannels(selected);
    });
});
~~~

For radio buttons, read the currently `checked` element in the group. There is no need to re-implement single-selection behavior that the browser already provides.

### 5.3. Single-select and multi-select

For single-select `<select>`, read `select.value`. For `<select multiple>`, read `selectedOptions` to get all currently selected options:

~~~javascript
const categorySelect = document.querySelector("#categories");

categorySelect.addEventListener("change", () => {
    const selectedValues = Array.from(categorySelect.selectedOptions)
        .map((option) => option.value);

    taskController.setCategories(selectedValues);
});
~~~

Do not assume `selectedIndex` is always a valid value. Users may clear selection or the control may start empty depending on configuration. Define default values, empty selection handling, and multi-select rules clearly in the data contract.

### 5.4. Text selection

For features such as highlighting passages, quoting, or searching within content, it may be necessary to know which text is selected. The `select` event applies to certain text input controls; the `selectionchange` event on `document` tracks changes to the document's selection range.

~~~javascript
document.addEventListener("selectionchange", () => {
    const selection = document.getSelection();
    const selectedText = selection ? selection.toString() : "";

    if (selectedText.trim().length > 0) {
        selectionController.preview(selectedText);
    }
});
~~~

Do not send selected content to the server or log it merely because the user highlighted text. Process it only when the feature genuinely requires it, respecting user privacy and content context.

## 6. Routing Events to the Controller Instead of Letting the View Decide Business Logic

Listeners should translate event data into meaningful operations. For example, a listener can extract `taskId` and `checked` from a checkbox and call `taskController.setCompleted(taskId, checked)`. Only the Model decides whether state can change.

Do not pass the entire DOM `Event` object into the Model. `Event` carries UI details such as `target`, `key`, `button`, and pointer coordinates; the Model has no need to know those details. The Controller should extract the needed data and translate it into a command or simple parameters.

A readable separation:

- View: HTML and functions that render state.
- Controller: listeners, interpreting user actions, coordination, and announcing results.
- Model: data, rules, and state-mutating operations.

When using a frontend framework, names and implementations may differ, yet responsibility boundaries remain useful. Do not create one giant Controller class containing every listener and every behavior in the entire app; group controllers by screen or related use cases.

## 7. Complete Example: Interactive Task List

The example below builds a simple task list. Users can add a task via a form, mark completion with a checkbox, and filter the list with a select box. HTML uses semantic controls; the Controller receives events; the Model holds state; the View renders data.

### 7.1. View in HTML

~~~html
<form id="task-form">
    <label for="task-title">Task title</label>
    <input id="task-title" name="title"
           required maxlength="120">
    <button type="submit">Add task</button>
</form>

<label for="task-filter">Filter tasks</label>
<select id="task-filter">
    <option value="all">All</option>
    <option value="open">Incomplete</option>
    <option value="done">Completed</option>
</select>

<ul id="task-list" aria-label="Task list"></ul>
<p id="task-status" role="status" aria-live="polite"></p>
~~~

Labels are associated with inputs via `for` and `id`. The submit button can be activated via keyboard. Checkboxes created in the list can also be toggled with `Space`. The `role=status` region announces update results to assistive technologies.

### 7.2. Model holding state and rules

~~~javascript
const taskModel = {
    tasks: [],
    filter: "all",

    add(title) {
        const task = {
            id: crypto.randomUUID(),
            title: title,
            completed: false
        };

        this.tasks.push(task);
        return task;
    },

    setCompleted(id, completed) {
        const task = this.tasks.find((item) => item.id === id);

        if (!task) {
            return null;
        }

        task.completed = completed;
        return task;
    },

    setFilter(filter) {
        const allowed = ["all", "open", "done"];

        if (!allowed.includes(filter)) {
            return false;
        }

        this.filter = filter;
        return true;
    },

    visibleTasks() {
        if (this.filter === "open") {
            return this.tasks.filter((task) => !task.completed);
        }

        if (this.filter === "done") {
            return this.tasks.filter((task) => task.completed);
        }

        return this.tasks;
    }
};
~~~

The Model knows nothing about the DOM, listeners, or input devices. It accepts simple data and mutates state according to requested operations. In real applications, rules may be more complex and data must be persisted via APIs or databases.

### 7.3. View rendering state

~~~javascript
const taskList = document.querySelector("#task-list");
const statusMessage = document.querySelector("#task-status");

const taskView = {
    render() {
        const tasks = taskModel.visibleTasks();
        taskList.replaceChildren();

        tasks.forEach((task) => {
            const item = document.createElement("li");
            item.dataset.taskId = task.id;

            const label = document.createElement("label");
            const checkbox = document.createElement("input");
            checkbox.type = "checkbox";
            checkbox.checked = task.completed;
            checkbox.dataset.action = "toggle";
            checkbox.dataset.taskId = task.id;

            const title = document.createElement("span");
            title.textContent = task.title;

            label.append(checkbox, title);
            item.append(label);
            taskList.append(item);
        });

        this.announce("Showing " + tasks.length + " tasks.");
    },

    updateTask(task) {
        const selector = 'li[data-task-id="' +
            CSS.escape(task.id) + '"]';
        const item = taskList.querySelector(selector);

        if (item) {
            item.classList.toggle("completed", task.completed);
        }
    },

    announce(message) {
        statusMessage.textContent = message;
    }
};
~~~

Use `textContent` to insert user-entered titles into the DOM as plain text. Do not concatenate untrusted data directly into `innerHTML`, as the browser may interpret it as HTML or scripts.

### 7.4. Controller receiving events

~~~javascript
const taskController = {
    create(rawTitle) {
        const title = rawTitle.trim();

        if (!title) {
            taskView.announce("Please enter a task title.");
            return false;
        }

        taskModel.add(title);
        taskView.render();
        taskView.announce("Task added.");
        return true;
    },

    toggle(id, completed) {
        const task = taskModel.setCompleted(id, completed);

        if (!task) {
            taskView.announce("Task not found.");
            return;
        }

        taskView.updateTask(task);
        taskView.announce(
            completed ? "Task completed." : "Task reopened."
        );
    },

    setFilter(filter) {
        if (!taskModel.setFilter(filter)) {
            return;
        }

        taskView.render();
    }
};

const taskForm = document.querySelector("#task-form");
const titleInput = document.querySelector("#task-title");
const filterSelect = document.querySelector("#task-filter");

taskForm.addEventListener("submit", (event) => {
    event.preventDefault();

    if (taskController.create(titleInput.value)) {
        taskForm.reset();
        titleInput.focus();
    }
});

taskList.addEventListener("change", (event) => {
    const target = event.target;

    if (!(target instanceof HTMLInputElement)) {
        return;
    }

    if (target.dataset.action !== "toggle") {
        return;
    }

    taskController.toggle(target.dataset.taskId, target.checked);
});

filterSelect.addEventListener("change", (event) => {
    taskController.setFilter(event.target.value);
});

taskView.render();
~~~

The example uses event delegation on `taskList` to receive `change` events from dynamically created checkboxes. When a checkbox changes, the Controller extracts `taskId` and `checked` and calls the Model. When filtering, the Controller updates the filter in the Model and asks the View to re-render.

When marking completed, the View only toggles the class on the corresponding row rather than re-rendering the entire list. This preserves focus on the checkbox the user just interacted with. When re-rendering an entire list, pay attention to preserving focus and keyboard position so users do not lose their interaction point.

This example stores state only in browser memory. If data needs to survive page reloads or be shared across users, the browser-side Controller must send requests to the server. The server must authenticate, authorize, validate data, and enforce business rules; browser-side state is not a trusted data source.

## 8. From UI Events to Server Requests

In web applications that persist data, an action may trigger an asynchronous request. For instance, the user marks a task completed; the browser Controller sends a command to an endpoint; the server Controller invokes a use case and returns the result.

~~~mermaid
sequenceDiagram
    actor User as User
    participant View as View / Browser
    participant Client as Client Controller
    participant Server as Server Controller
    participant Model as Model / Use Case
    User->>View: Check checkbox
    View->>Client: change event
    Client->>Server: PATCH /tasks/{id}
    Server->>Model: setCompleted(id, true)
    Model-->>Server: Business result
    Server-->>Client: HTTP response
    Client->>View: Update display state
~~~

Example of sending a request:

~~~javascript
async function updateTaskOnServer(taskId, completed) {
    const response = await fetch(
        "/api/tasks/" + encodeURIComponent(taskId),
        {
            method: "PATCH",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({ completed: completed })
        }
    );

    if (!response.ok) {
        throw new Error("Unable to update task.");
    }

    return response.json();
}
~~~

The snippet illustrates a JSON request; real applications need authentication and CSRF mechanisms appropriate to their deployment configuration. Never trust client data merely because it came from a rendered UI. The server must verify IDs, ownership, current state, and data types.

With asynchronous requests, decide how the UI reacts when a request fails. You can keep the old state until the server confirms, or update optimistically and roll back if the server rejects. If multiple requests edit the same resource concurrently, handle out-of-order responses and version conflicts.

Do not send requests on every `pointermove` or `keydown` event unless the operation requires it. Batch changes, debounce, or throttle where appropriate, and send meaningful commands instead of streaming raw event sequences to the server.

## 9. Accessibility: Every Action Must Work by Keyboard

Interactive applications must work across multiple input modalities. A feature usable only with a mouse creates barriers for keyboard users, assistive technology users, and some touch device users.

Key principles:

- Use `button` for actions, `a` for navigation, `input` for text entry, and `select` for choices.
- Associate `label` with controls via `for`/`id` or wrap the control inside `label`.
- Ensure logical `Tab` order and always-visible focus indicators.
- Do not use color as the sole indicator of state.
- Provide appropriate status announcements, such as `role=status` or `aria-live`.
- Do not arbitrarily intercept and block `Tab`, `Enter`, `Space`, or `Escape` without an equivalent alternative behavior.
- When creating custom widgets such as menus, comboboxes, or listboxes, implement complete keyboard rules and proper ARIA attributes.
- For drag-and-drop actions, provide a keyboard or button-based alternative.

For example, a custom button built from a `div` must manually handle `role`, `tabindex`, and activation keys. Using a real `button` lets the browser supply most of that behavior automatically:

~~~html
<button type="button" id="delete-task">
    Delete task
</button>
~~~

When opening a dialog, move focus into an appropriate area inside it; when closing it, return focus to the element that opened it. For menus and comboboxes, do not invent custom arrow-key navigation without defining a clear interaction model and focus state.

## 10. Managing Focus and Post-Interaction State

Focus indicates which element currently receives keyboard input. After an action, focus placement directly affects whether the user can continue using the application.

Useful rules:

- After submitting a form and re-rendering, keep focus on the appropriate field or move it to the result announcement if the flow requires it.
- When deleting a focused item, move focus to the next logical element.
- When opening a dialog, move focus into the dialog and trap navigation within the dialog according to modal behavior.
- When closing a dialog, return focus to the control that opened it.
- When rendering a list, avoid replacing the entire DOM if doing so loses focus, reading position, or input state.
- When updating content asynchronously, announce results without abruptly moving focus unless necessary.

You can inspect the focused element via `document.activeElement`. However, do not use focus as a substitute for status announcements. Assistive technology users need meaningful announcements when results change.

## 11. Security When Handling Events and Input Data

Events coming from the browser do not guarantee valid or trustworthy data. Users can modify the DOM, tamper with requests, call endpoints directly, or submit values absent from selection lists.

Principles:

1. **Re-validate on the server.** Browser-side validation improves UX, but does not replace server-side validation and business rules.
2. **Do not trust `data-*` attributes or hidden inputs.** They are merely client data that can be altered. IDs, permissions, prices, and states must be verified on the server.
3. **Use `textContent` for text.** Avoid passing untrusted strings into `innerHTML` or HTML-executing APIs without proper sanitization.
4. **Encode URLs and request payloads.** Use proper URL encoding and JSON serialization rather than string-concatenating data into requests.
5. **Protect state-changing requests.** Use authentication, authorization, and CSRF protection suited to your cookie/session mechanism.
6. **Rate-limit and size-limit.** Rapid repeated events or continuous requests can create heavy load; the server needs appropriate limits.
7. **Do not log unnecessary sensitive data.** Selected text, input values, and identifiers must be handled only for clear purposes.

## 12. Testing Interactions

Event testing must verify both View reactions and Model/Controller behaviors. Confirming a listener was called is not enough to prove the feature works properly.

Testing can be divided by scope:

| Scope | What to Verify |
|---|---|
| View | Semantic elements, labels, visual state, announcements, and focus |
| Controller | Events are interpreted accurately, data extracted properly, and appropriate actions invoked |
| Model | State-transition rules, valid choices, and invalid input handling |
| Integration | Requests, responses, authentication, authorization, and UI updates after server results |
| Accessibility | `Tab` navigation, `Enter`/`Space` activation, announcements for assistive technologies |

Scenarios to test:

- Pressing `Enter` in a form submits the operation exactly once.
- Toggling a checkbox via mouse or `Space` updates the same state.
- Changing a `select` via mouse or arrow keys applies the right filter.
- Keyboard shortcuts do not interfere while the user is typing via an IME.
- Clicking a child element inside a button is still handled properly via event delegation.
- When a request fails, the UI displays an error and state does not drift.
- Unauthorized users cannot execute operations by calling endpoints directly.
- When the list re-renders, focus is not unexpectedly lost.

Combine unit tests for the Model and Controller with component or browser tests for real interactions. Certain focus, pointer, and keyboard behaviors can only be fully verified when running inside a browser.

## 13. Common Design Mistakes

| Mistake | Consequence | How to Fix |
|---|---|---|
| Attaching every listener to `document` | Controller is hard to manage and unrelated events are processed | Register on the appropriate element or UI region |
| Using a `div` to fake a button | Lacks keyboard behavior and semantics | Use `button` or standard HTML controls |
| Supporting only `mouseover` | Touch and keyboard users cannot access the feature | Provide click/focus or alternative controls |
| Calling `stopPropagation` unnecessarily | Parent component listeners miss events | Block bubbling only when explicitly required |
| Passing DOM `Event` into the Model | Model depends on browser and UI details | Controller extracts data and builds a command |
| Treating client data as trustworthy | Permissions, IDs, or states can be forged via raw requests | Verify data and permissions on the server |
| Re-rendering the entire DOM after every action | Lost focus, input state, and performance | Update only needed parts or restore focus |
| Sending requests on every motion event | Heavy load and unstable responses | Debounce, throttle, or batch actions |

## 14. Process for Designing an MVC Interaction

When adding a new interaction, follow these steps:

1. Identify the user action and expected outcome.
2. Choose a semantic HTML control suited to the action.
3. Choose the right event type: `click`, `keydown`, `input`, `change`, `submit`, or pointer event.
4. Determine which View owns the listener and whether event delegation can be used.
5. Extract required data from the event in the Controller.
6. Translate it into an explicit command and ask the Model to execute rules.
7. Update the View from the new state; manage focus and announcements.
8. If persistence on the server is needed, send the request and handle errors, pending states, and async results.
9. Test mouse, keyboard, selection, accessibility, and request failure cases.

Not every interaction needs a custom listener. Use standard HTML and default browser behavior whenever possible. Only write custom handling when the application needs specialized behavior that standard controls do not provide.

## 15. Key Takeaways

Keyboard, mouse, and selection events are View inputs in interactive MVC. The Controller receives events, extracts needed information, and translates them into meaningful actions. The Model manages state and rules; the View displays the new result.

Choose the right event types, understand event lifecycle and bubbling, prefer semantic HTML controls, support keyboards and assistive technologies, keep DOM details separate from the Model, and verify all critical data on the server. For asynchronous interactions, manage errors, focus, and state when requests fail.

A well-designed interaction flow lets users perform the same action through their preferred input method, keeps the Controller easy to follow, and preserves consistent business rules regardless of which UI surface initiates the action.
