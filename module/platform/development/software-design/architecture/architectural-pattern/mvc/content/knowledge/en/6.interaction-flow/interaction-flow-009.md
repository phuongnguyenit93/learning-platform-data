# Avoiding Update Loops Between Model and View

In the **Model–View–Controller (MVC)** pattern, the Model manages application state and rules, the View presents that state, and the Controller receives interactions and orchestrates changes. When a user edits data, the View sends the action intent to the Controller; the Controller calls the appropriate operation to update the Model; after state changes, the View receives the new data and re-renders.

This cycle is essential. Problems arise when an update triggers the very processing path that produced it. For instance, the Model notifies of a change, the View updates an input field, the field's change event is treated as a new user edit, the Controller writes the value back to the Model, and the Model notifies again. A single change can trigger multiple repeated updates, wasting resources, flickering the UI, writing redundant data, or even causing an infinite loop.

This lesson explains how to identify update loops between Model and View, distinguish user-initiated events from programmatic updates, and design a unidirectional flow through the Controller so state stays consistent.

## 1. The Normal Update Cycle in MVC

A valid interaction normally has two-way information flow yet one-way change decision:

1. **Model → View:** View receives current state and renders it.
2. **View → Controller:** View emits an event when the user performs an action.
3. **Controller → Model:** Controller translates the action into a command or update request.
4. **Model → View:** After state changes, the View is notified or pulls a new snapshot to render.

For example, a user edits a profile name:

- View displays current name as "An".
- User enters "An Nguyễn" and submits the change.
- Controller receives the input, validates it, and invokes the update profile use case.
- Model saves the new name if valid.
- View receives the new state and displays "An Nguyễn".

This flow can be illustrated as follows:

~~~mermaid
sequenceDiagram
    actor User as User
    participant V as View
    participant C as Controller
    participant M as Model

    M-->>V: Current state
    V-->>User: Display data
    User->>V: Edit name and submit
    V->>C: UserEdit(name)
    C->>M: updateName(name)
    M->>M: Check and update state
    M-->>V: Notify new state
    V-->>User: Display new name
~~~

Events flowing from Model back to View are normal. What must be avoided is the View treating programmatic data rendering as a fresh user interaction and re-emitting the same update command.

## 2. What Is an Update Loop Between Model and View?

An update loop (or feedback loop) occurs when a change in one component triggers a change in another component, which in turn triggers a change back without a clear stopping condition.

A typical sequence:

1. Model changes property `name`.
2. Model fires a notification to the View.
3. View calls `setText(name)` to update the input field.
4. The input field's listener fires a change event.
5. View forwards that event to the Controller as if the user had just typed it.
6. Controller calls `model.setName(name)` again.
7. Model fires a notification again.
8. The cycle repeats.

~~~mermaid
flowchart TD
    M[Model changes] --> N[Model notifies]
    N --> V[View renders data]
    V --> E[View listener fires event]
    E --> C[Controller treats as user action]
    C --> U[Controller updates Model]
    U --> M
    style E stroke:#c55,stroke-width:2px
~~~

Not every feedback loop is infinite. Some frameworks emit events automatically when code invokes a setter; some binding mechanisms detect equal values and stop when values do not change. Even so, without understanding framework behavior, an application can suffer redundant updates or subtle loops.

## 3. Common Causes

### 3.1. Programmatic UI Updates Treated as User Actions

This is the most common cause. Many UI toolkits emit property-changed or document-changed notifications even when values are updated by code.

Example:

~~~java
// Illustrates listener wiring prone to creating a loop.
model.addNameListener(view::setName);
view.addNameListener(model::setName);
~~~

Both listeners are wired directly to each other. If `view.setName()` fires an event identical to user input, the Model receives a new update command again.

### 3.2. Model Notifies Even When Value Has Not Changed

A naive setter might always emit an event:

~~~java
public void setName(String name) {
    this.name = name;
    notifyNameChanged(name);
}
~~~

If the View re-renders the exact same value and its listener sends it back to the Model, the Model keeps emitting notifications. Even with no actual data change, the full cycle runs repeatedly.

### 3.3. Multiple Copies of State Held Across Places

An application may hold the profile name in the Model, Controller, ViewModel, component state, and a separate JavaScript variable. When each copy has write authority, they can update back and forth and overwrite one another.

For example, the Model normalizes the name to "An Nguyễn", the View holds a draft `"  An Nguyễn  "`, and another listener sends the unnormalized draft back to the Model. The copies continuously try to sync without agreeing on transformation rules.

### 3.4. Asymmetric Two-Way Transformations

A value formatted for display and parsed back on input may not match the original. For instance:

- Model stores number `1234.50`.
- View displays `1.234,50` in Vietnamese locale.
- Listener parses the string using a different locale, producing `1.2345` or an error.
- Model emits notification with the altered value.
- View reformats and keeps firing events.

Formatting and parsing require explicit rules; never automatically treat every display formatting change as new user input.

### 3.5. Listeners Registered Multiple Times or Never Removed

When a screen reopens, the Controller or View may register an additional listener without removing the old one. A single Model change then triggers multiple callbacks, each updating the View or Model. While not strictly an infinite loop, it creates duplicate updates and escalates processing counts.

### 3.6. Asynchronous Updates Arriving Out of Order

An older save request may complete after a newer request. If the older response overwrites newer state on the View, users see data jump backward. If the View automatically sends a compensating change back, the application generates further unnecessary updates.

For async operations, control versions, sequence numbers, or request identifiers so only still-relevant responses are applied.

## 4. Distinguishing User Events from Programmatic Updates

This is the single most important principle for avoiding loops.

| Change Type | Example | How to Handle |
|---|---|---|
| User-initiated event | User types in name box, picks date, clicks Save | View emits event or command to Controller |
| Render-driven update | Controller or Model asks View to display new name | View updates UI without re-emitting user command |
| Internal Model update | Model normalizes data, computes derived state | Model notifies of change only after state actually changes |
| Async response | Server returns profile save result | Controller verifies response is still current, then updates Model/View |

Avoid using one generic callback for all changes if the app needs to distinguish event origins. Callback names and contracts should reflect intent, such as `onUserEditedName` instead of `onNameChanged` when the callback applies only to user actions.

## 5. Designing Unidirectional Flow Through the Controller

A clear organization lets the Controller bridge the View and the Model:

- View emits meaningful events representing user actions.
- Controller receives events and invokes business commands.
- Model mutates state and emits notifications or returns a new snapshot.
- View only renders the snapshot.

~~~mermaid
flowchart LR
    U[User] -->|Action| V[View]
    V -->|User event / command| C[Controller]
    C -->|Invoke use case| M[Model]
    M -->|State change / snapshot| C
    C -->|Render data| V
~~~

In some MVC variants, the Model notifies observing Views directly. That remains valid provided Views only update presentation and never re-emit user events. When strict flow control is needed, the Controller can act as intermediary receiving notifications and instructing the View to render.

Crucially, the Model does not need to know specific Views, and the View must never modify the Model merely while displaying data.

## 6. Java Example: Preventing Render Updates from Firing Back to Model

Suppose a profile name editing screen uses a text input. The example below is illustrative Java UI-style code; exact listener APIs depend on the framework.

### 6.1. Model Notifies Only When State Actually Changes

~~~java
public record ProfileSnapshot(String displayName) {}

public class ProfileModel {
    private String displayName;
    private final List<Consumer<ProfileSnapshot>> listeners =
            new ArrayList<>();

    public ProfileModel(String displayName) {
        this.displayName = displayName;
    }

    public ProfileSnapshot snapshot() {
        return new ProfileSnapshot(displayName);
    }

    public void rename(String requestedName) {
        String normalized = requestedName == null
                ? ""
                : requestedName.trim();

        if (Objects.equals(displayName, normalized)) {
            return;
        }

        displayName = normalized;
        ProfileSnapshot current = snapshot();

        for (Consumer<ProfileSnapshot> listener :
                List.copyOf(listeners)) {
            listener.accept(current);
        }
    }

    public Subscription addListener(Consumer<ProfileSnapshot> listener) {
        listeners.add(listener);
        return () -> listeners.remove(listener);
    }
}
~~~

The Model normalizes the name and compares it with current state before emitting a notification. If the value did not change, there is no reason to emit a new update event.

In real applications, manage listener registration and removal according to screen lifecycle. If the Model is accessed from multiple threads, the listener list and notification dispatch also require proper synchronization.

### 6.2. View Separates Rendering from User Input Events

~~~java
public class ProfileView {
    private boolean rendering;
    private Consumer<String> userEditHandler = value -> {};

    public void onUserEdit(Consumer<String> handler) {
        this.userEditHandler = handler;
    }

    // Called when Model/Controller asks to render a snapshot.
    public void render(ProfileSnapshot state) {
        rendering = true;
        try {
            nameField.setText(state.displayName());
        } finally {
            rendering = false;
        }
    }

    // Attached to the input field's listener.
    private void handleTextChanged(String value) {
        if (rendering) {
            return;
        }

        userEditHandler.accept(value);
    }
}
~~~

When the View updates the input field during rendering, the `rendering` flag prevents the listener from re-emitting a user event. The flag must be reset in a `finally` block so it never remains stuck in the wrong state if a UI update throws an error.

This is a defensive guard at the View, not a substitute for unidirectional flow design. Some frameworks provide APIs to set values without firing user events, or explicitly distinguish programmatic events from user events; prefer the framework's built-in mechanism whenever available.

### 6.3. Controller Connects the Components

~~~java
public class ProfileController {
    private final ProfileModel model;
    private final ProfileView view;
    private Subscription modelSubscription;

    public ProfileController(ProfileModel model, ProfileView view) {
        this.model = model;
        this.view = view;
    }

    public void start() {
        if (modelSubscription != null) {
            return;
        }

        view.onUserEdit(this::handleUserEdit);
        modelSubscription = model.addListener(view::render);
        view.render(model.snapshot());
    }

    private void handleUserEdit(String value) {
        model.rename(value);
    }

    public void stop() {
        if (modelSubscription != null) {
            modelSubscription.close();
            modelSubscription = null;
        }
        view.onUserEdit(value -> {});
    }
}
~~~

The Controller bridges user events to Model update commands. The Model publishes a new snapshot; the View renders the snapshot without sending back a spurious input event. `stop()` cancels the subscription when the screen closes; `start()` prevents duplicate registration if called multiple times.

## 7. Do Not Notify When State Is Unchanged

Checking for real state change is a useful safeguard. If the Model fires an event on every setter call, redundant updates cascade.

Example:

~~~java
public void setQuantity(int newQuantity) {
    if (this.quantity == newQuantity) {
        return;
    }

    this.quantity = newQuantity;
    notifyQuantityChanged(newQuantity);
}
~~~

For complex types, equality checks should rely on business meaning. For instance, two monetary values might share the same numeric amount with different scales; if policy treats them as equivalent, use an appropriate semantic comparison rather than raw representation. Never notify merely because a new object instance was constructed if its content did not change.

Equality checks alone do not solve every loop. If each render produces a slightly different value due to timestamps, formatting, random numbers, or unstable normalization, the cycle can continue. Ensure transformation functions are deterministic with clear ownership.

## 8. Be Careful with Two-Way Binding

Some frameworks offer two-way binding to automatically sync Model and View properties. This is convenient for simple forms, yet requires understanding exactly when binding writes data and when it emits events.

Conceptual illustration:

~~~text
Model.name  <---- two-way binding ---->  TextField.text
~~~

If both sides apply formatters, validators, or setters with side effects, a change on one side can trigger a reverse change on the other.

Apply these principles:

- Use two-way binding only for simple values with clear conversion rules.
- Separate work-in-progress input (draft) from confirmed business values when data requires validation or conditional persistence.
- Use converters/parsers with consistent error handling and locale rules.
- Check equality before writing back to avoid no-op updates.
- Avoid placing side effects like database saves or business commands inside setters called automatically by binding.
- When supported by the framework, distinguish programmatic updates from user actions or suspend/unbind during render.

For complex business logic, unidirectional flow through the Controller is usually easier to trace than letting automatic binding decide when the Model changes.

## 9. Separating Draft State and Committed State

Not every keystroke a user types belongs immediately in the business Model. A form can maintain its own draft state:

- **Draft state:** content the user is actively editing, possibly incomplete or invalid.
- **Committed state:** state validated and accepted by the use case.

For example, while typing a quantity, the View may temporarily hold `"12x"`. That string is not yet a valid quantity to write into the Model. When the user submits the form, the Controller parses the string into a number, checks formatting, and invokes the use case. The Model then enforces business rules such as available stock.

Separating draft and committed state spares the Model from continuously receiving transient, invalid inputs while reducing the chance of two-way binding creating loops.

~~~mermaid
flowchart TD
    U[User types] --> D[Draft state in View]
    D -->|Submit| C[Controller]
    C --> V[Validate format]
    V -->|Invalid| E[Return errors to View]
    V -->|Valid| M[Model / Use case]
    M --> R[Check rules and update]
    R --> S[Committed state]
    S --> W[View renders snapshot]
~~~

## 10. Asynchronous Updates and Response Ordering

In web applications, users may edit data multiple times before an earlier request finishes. For example:

1. User changes address to A and sends request 1.
2. User changes address to B and sends request 2.
3. Request 2 finishes first and displays B.
4. Request 1 finishes later and overwrites the UI with A.

This is an update ordering issue that can make the View and Model appear to flip back and forth. Mitigations include:

- Attaching a version or request identifier to each submission.
- Applying responses only if they still correspond to the latest version.
- Using optimistic concurrency or a version field when multiple operations can write the same record.
- Canceling superseded requests if the operation and platform allow.
- Clearly distinguishing saving, saved, and save-failed states.

Do not rely on debounce or delay as the sole correctness mechanism. Debouncing reduces request volume during rapid typing, but does not guarantee responses arrive in order.

## 11. Managing Listener and Subscription Lifecycles

A registered listener is a link that must be managed. When a View or Controller is disposed, remove listeners so stale callbacks do not keep firing.

Warning signs to check for:

- Opening a screen multiple times increases callback counts on each open.
- The Model retains references to closed Views.
- A single change triggers multiple stale Views to re-render.
- Stale callbacks overwrite data on the active screen.

A subscription can return a handle for cancellation:

~~~java
public interface Subscription extends AutoCloseable {
    @Override
    void close();
}
~~~

The Controller holds the handle and calls `close()` when the screen ends. Specific implementation details depend on the framework, yet the rule holds: every listener must have an explicit lifecycle.

## 12. Testing to Detect Update Loops

Tests should check more than the final value. Verify update counts and notification counts to catch redundant cycles.

Scenarios to test:

1. When the Model changes once, the View receives one corresponding render.
2. When the View renders programmatically, the Controller receives no spurious input event.
3. When the user edits a value, the Controller dispatches exactly one update command.
4. When the Model receives an equivalent value again, no new notification is emitted.
5. Opening and closing a screen repeatedly leaves no stale listeners active.
6. When two async requests complete out of order, the older response does not overwrite newer state.
7. When validation fails, draft state remains displayable for correction without writing bad data into the Model.

Example checking notification count:

~~~java
AtomicInteger notifications = new AtomicInteger();
model.addListener(snapshot -> notifications.incrementAndGet());

model.rename("An Nguyễn");
assertEquals(1, notifications.get());

// Assigning the same value again produces no new notification.
model.rename("An Nguyễn");
assertEquals(1, notifications.get());
~~~

In UI tests, count how many times user-input handlers fire during programmatic rendering. The expectation is that programmatic rendering never triggers reverse update commands.

## 13. Approaches That Often Cause Problems

### Adding Only a Boolean Flag in the Controller

An `updating` flag can block feedback callbacks in simple cases, yet with multiple threads or multiple properties updating together, a shared flag can suppress valid events. If using a flag, narrow its scope, guarantee reset via `finally`, and understand execution threads.

### Using Delays to Wait for Loops to Stop

Adding `sleep`, timers, or debounces does not fix the root cause regarding event origin and state ownership. It merely slows the loop down or hides race conditions.

### Writing to the Model in Every UI Change Callback

Not every UI property change represents business intent. Programmatic renders, focus changes, formatting, or value restorations can all trigger callbacks. Emit explicit commands only from user actions.

### Letting View and Model Call Each Other's Setters Directly

Direct bidirectional coupling makes flow hard to observe and control. Use the Controller or a well-governed binding mechanism as the intermediary.

### Emitting Notifications While the Model Is in an Incomplete State

If a use case updates multiple properties, notifying after each setter causes the View to render inconsistent intermediate states. Batch changes into one operation or publish a snapshot after the update finishes.

## 14. Checklist for Reviewing Model–View Update Flows

- [ ] Model is the source of truth for confirmed business state.
- [ ] View distinguishes user events from render-driven updates.
- [ ] Controller receives commands and orchestrates Model mutations.
- [ ] View never mutates the Model merely because it is rendering a new snapshot.
- [ ] Model emits notifications only when state genuinely changes.
- [ ] Two-way conversions use deterministic parse/format rules.
- [ ] Draft state is separated from committed state when forms need validation.
- [ ] Listeners are registered once and removed according to lifecycle.
- [ ] Stale async responses cannot overwrite newer state.
- [ ] Related updates are grouped into a single consistent notification.
- [ ] Tests verify both final values and callback/render counts.

## Conclusion

Update loops between Model and View arise when a change triggers an unnecessary reverse update—commonly because render events are mistaken for user input, setters always notify, or multiple layers hold write authority over state. Keep the Model as the source of truth, have Views emit user events to the Controller, render only Model data, and notify only when state genuinely changes. When two-way binding is needed, control event origins, separate draft inputs from committed data, and manage listener lifecycles. Clear boundaries keep UI updates stable, prevent redundant writes, and keep MVC interaction flows testable.
