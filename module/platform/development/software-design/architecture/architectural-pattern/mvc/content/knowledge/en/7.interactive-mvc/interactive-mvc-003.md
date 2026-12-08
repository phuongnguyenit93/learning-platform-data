# Change Notification Using Observer and Subscription Mechanisms

## Objectives

In interactive MVC, the Model can change after a user action or after the application receives new data. The View needs to know when state changes so it can update the displayed content. If the Model directly calls each concrete View, components become tightly coupled and difficult to extend.

The Observer pattern solves this problem with a subscription-based notification mechanism. One object emits notifications when changes occur; interested objects subscribe beforehand to receive events. The Model does not need to know specifically who is listening, while the View can start or stop receiving notifications according to its lifecycle.

This lesson presents the role of Observer in MVC, how to subscribe and unsubscribe, how to pass change data, and issues related to lifecycle, execution threads, errors, and testing. The content also distinguishes long-lived interactive applications from request–response web applications.

After completing this lesson, learners will be able to:

- Explain the roles of publisher/subject and observer.
- Describe the flow where the Model emits notifications and the View updates.
- Design subscribe and unsubscribe APIs with explicit lifecycles.
- Choose appropriate event payloads and avoid sharing arbitrarily mutable state.
- Distinguish direct Observer from publish–subscribe via an event bus.
- Identify duplicate registration bugs, listener leaks, duplicate updates, and concurrency issues.
- Test emitting, receiving, and stopping notifications in an MVC application.

## 1. The Problem: The View Needs to Know When the Model Changed

Consider a task management application. The Model holds the task list and completion status. The user can add a task, mark one as completed, or delete an item.

When state changes, the UI needs to update:

- The list displays an added or removed item.
- The incomplete-task counter is recalculated.
- The progress bar reflects the new status.
- A summary area updates the total number of tasks.

If the Controller had to call each update method on every View after every action, the Controller would have to know the UI structure. When adding a new View, such as a statistics table or chart, endpoints and control flows might also have to be modified.

Another approach is letting the Model directly call concrete UI objects:

    model.setListView(listView);
    model.setProgressView(progressView);
    model.setSummaryView(summaryView);

This approach also creates coupling: the Model must know each View type. If the UI changes, the Model is affected even when business rules remain unchanged.

Observer creates a shared communication point. Views subscribe to changes on the Model. When the Model updates state, it emits notifications to registered listeners. The Model only works with an observer contract and does not need to know concrete UI classes.

## 2. Components of the Observer Pattern

The Observer pattern typically has two main roles:

**Subject / Publisher** is the object that owns the state or emits notifications. It maintains a list of listeners, provides subscribe and unsubscribe operations, and notifies them when an appropriate event occurs.

**Observer / Subscriber** is an object interested in events. It registers with the publisher and provides a handler function for when notifications arrive.

A notification (event) describes what happened or carries the data needed for subscribers to react. An event may simply indicate which property changed, carry old/new values, or carry an immutable snapshot of state.

    View A -------- subscribe --------\
                                       \
    View B -------- subscribe ----------> Model / Subject
                                       /
    View C -------- subscribe --------/

    User
        |
        v
    Controller
        |
        | invoke behavior
        v
    Model / Subject
        |
        | emit event
        +----------> View A
        +----------> View B
        +----------> View C

This flow separates two communication directions:

- Command direction: the View forwards user actions to the Controller; the Controller invokes behaviors or use cases.
- Notification direction: the Model emits events when state changes; subscribed Views receive events and re-render.

Observer does not replace the Controller. It solves change notification, while the Controller still coordinates interactions and user commands.

### Observer contract

A minimal contract can be:

    @FunctionalInterface
    public interface Observer<E> {
        void onEvent(E event);
    }

The publisher provides a registration operation:

    public interface Subscription extends AutoCloseable {
        @Override
        void close();
    }

`Subscription` represents one specific registration. When the View no longer needs to receive events, it calls `close()` to unsubscribe. This approach makes registration lifecycle ownership clearer than having the View find and remove its listener via a call detached from the original registration.

## 3. Update Flow in Interactive MVC

A typical flow can proceed as follows:

1. When the View is initialized, it registers an observer with the Model.
2. The View reads the initial state to render the UI for the first time.
3. The user interacts with the View, such as clicking an add-task button.
4. The View forwards the action to the Controller.
5. The Controller invokes the appropriate behavior on the Model or application service.
6. The Model validates conditions, updates valid state, and emits an event.
7. The View receives the event and re-renders the relevant UI parts.
8. When the View is closed or leaves the screen, it cancels the subscription.

It is important that the Model emits notifications after the change has completed and state can be observed consistently. If a notification is emitted mid-way while an operation is still updating multiple fields, the View may read an incomplete state.

### Example: adding a task and updating the list

Suppose the user clicks the “Add” button. The View sends the title to the Controller. The Controller calls the Model to add the item. The Model validates the title, updates the list, and emits an event. Both the list and the counter can receive that same event.

    User clicks “Add”
             |
             v
       TodoView
             |
             v
       TodoController
             |
             v
         TodoModel
          /     \
         /       \
        v         v
    ListView   SummaryView
        |         |
        v         v
     Render     Render

`ListView` and `SummaryView` do not need to be called individually by the Controller. They receive notifications on their own because they subscribed earlier.

## 4. Java Example: Model Emits Events, View Subscribes

The following example illustrates a Model managing a task list. For clarity, the code assumes all operations on the Model and callbacks happen on the same UI thread. Multithreading handling will be discussed in later sections.

### Defining data and events

    public record TodoItem(String title, boolean completed) {
    }

    public record TodoChanged(List<TodoItem> items) {
        public TodoChanged {
            items = List.copyOf(items);
        }
    }

`TodoItem` is immutable data. `TodoChanged` carries a snapshot of the list at the moment the event is emitted. `List.copyOf` creates a list that cannot be modified via a reference shared with subscribers.

### Defining Observer and Subscription

    @FunctionalInterface
    public interface Observer<E> {
        void onEvent(E event);
    }

    @FunctionalInterface
    public interface Subscription extends AutoCloseable {
        @Override
        void close();
    }

### Building the Model

    public final class TodoModel {
        private final List<TodoItem> items = new ArrayList<>();
        private final List<Observer<TodoChanged>> observers = new ArrayList<>();

        public Subscription subscribe(Observer<TodoChanged> observer) {
            Objects.requireNonNull(observer);
            observers.add(observer);

            return new Subscription() {
                private boolean closed;

                @Override
                public void close() {
                    if (!closed) {
                        closed = true;
                        observers.remove(observer);
                    }
                }
            };
        }

        public void add(String rawTitle) {
            String title = Objects.requireNonNull(rawTitle).trim();

            if (title.isEmpty()) {
                throw new IllegalArgumentException("Title must not be blank");
            }

            items.add(new TodoItem(title, false));
            publish();
        }

        public void complete(int index) {
            TodoItem current = items.get(index);

            if (!current.completed()) {
                items.set(index, new TodoItem(current.title(), true));
                publish();
            }
        }

        public List<TodoItem> snapshot() {
            return List.copyOf(items);
        }

        private void publish() {
            TodoChanged event = new TodoChanged(snapshot());

            // Iterate over a copy so listeners can subscribe/unsubscribe
            // during callbacks without mutating the active loop.
            for (Observer<TodoChanged> observer : List.copyOf(observers)) {
                observer.onEvent(event);
            }
        }
    }

The Model provides meaningful behaviors such as `add()` and `complete()`. Each behavior validates required conditions itself, updates state, and only then calls `publish()`. The Model does not need to know whether subscribers are a list, a counter, or a chart.

`Subscription.close()` cancels the exact registration it represents. Calling `close()` multiple times does not cause errors because the operation is guarded by the `closed` flag. The example uses `ArrayList` and assumes a single thread; it should not be used as-is if multiple threads concurrently subscribe, unsubscribe, or update the Model.

### Controller coordinating commands

    public final class TodoController {
        private final TodoModel model;

        public TodoController(TodoModel model) {
            this.model = model;
        }

        public void addItem(String title) {
            model.add(title);
        }

        public void completeItem(int index) {
            model.complete(index);
        }
    }

The Controller receives actions from the UI and calls the Model's API. In larger applications, the Controller typically calls an application service instead of holding the Model directly; this example focuses on how Observer works in a small interactive MVC setup.

### View subscribing and rendering

    public final class TodoView implements AutoCloseable {
        private final TodoController controller;
        private final Subscription subscription;

        public TodoView(TodoModel model, TodoController controller) {
            this.controller = controller;
            this.subscription = model.subscribe(this::onModelChanged);

            // Display current state immediately when View is created.
            render(model.snapshot());
        }

        public void onAddClicked(String title) {
            controller.addItem(title);
        }

        public void onCompleteClicked(int index) {
            controller.completeItem(index);
        }

        private void onModelChanged(TodoChanged event) {
            render(event.items());
        }

        private void render(List<TodoItem> items) {
            // Update list, counter, and UI components.
        }

        @Override
        public void close() {
            subscription.close();
        }
    }

The View registers the callback upon initialization and renders the initial snapshot. When receiving `TodoChanged`, the View updates the UI. When the View closes, `close()` unsubscribes so the Model does not keep holding a reference to the View.

In a real UI, `render()` will update widgets or components. The View should not directly mutate the Model's internal list inside the callback; it only reflects the received state.

## 5. Subscribing and Unsubscribing According to Lifecycle

A subscription is a time-bounded relationship. A View should only receive notifications while it still exists and remains interested in that Model.

### Subscribing when the View is ready

Registration can happen in the constructor, an initialize method, or a framework lifecycle hook. Choose a point when the View already has all components required for rendering and callbacks can run safely.

If the View needs data immediately, define the initialization mechanism clearly:

- The publisher replays the current snapshot immediately upon subscription (replay).
- The View subscribes and then reads the current snapshot itself.
- A dedicated method such as `subscribeAndReplay()` combines both.

Each View should not have to guess whether the publisher replays state. The contract must state the initial behavior explicitly.

In multithreaded environments, the “subscribe then read snapshot” sequence can leave a gap between the two steps where a change is missed or received twice. When strict consistency is required, the publisher should provide subscribe-with-snapshot under an explicit synchronization mechanism, or use an event stream with offset/version.

### Unsubscribing when the View ends

If the publisher retains a listener, the listener can retain references to the View and the entire UI tree. When a View is closed without unsubscribing, the publisher keeps the View alive in memory. This is a form of memory leak.

Moments when unsubscribing should occur:

- A desktop window is closed.
- A frontend component is unmounted.
- A screen switches to a different Model.
- The user leaves an interactive session.
- A subscription needed only for a short task has completed.

In Java, `Subscription` can be managed using try-with-resources when the lifecycle is scoped to a single block:

    try (Subscription subscription = model.subscribe(observer)) {
        runInteraction();
    }

When exiting the block, `close()` is called automatically. For Views whose lifecycle spans beyond one method, store the `Subscription` as a field and close it in the corresponding lifecycle hook.

### Avoiding duplicate registration

If `subscribe()` is called on every re-render, a View can receive the same event multiple times. The consequence is repeated renders, duplicate processing, or unintended side effects.

Normally, subscribe once during initialization and unsubscribe once at the end of the lifecycle. If you need to switch the observed object, cancel the old subscription before creating a new one.

## 6. Choosing Notification Content

An event is a contract between publisher and subscriber. Event design affects coupling, extensibility, and consistency.

### State notification or event notification?

There are two common ways to deliver information:

**Change notification:** The event indicates that part of state changed, such as `TodoItemsChanged`. Subscribers read a new snapshot or issue a query to get the current data.

**Data-carrying notification:** The event contains the snapshot or the new data subscribers need to update immediately.

A “something changed” notification can reduce event size, yet forces subscribers to read the Model again. A snapshot helps subscribers render consistently with the emission timestamp, though it can transfer more data.

Choose based on state size and subscriber count. If an event only carries a single metric like `totalCount`, make sure subscribers do not need other fields to update accurately.

### Avoiding passing mutable objects

Do not emit a reference to a mutable `List` or entity and let all subscribers share it. One subscriber accidentally mutating the data can cause other subscribers to see incorrect state.

You can use:

- Immutable records or value objects.
- Unmodifiable snapshot lists.
- Event DTOs containing only fields subscribers are permitted to read.
- Version or sequence numbers if stale notifications must be detected.

Do not send an entire persistence entity just because it happens to be available in the Model. Public events should reflect information subscribers need without exposing internal structure.

### Naming events after what happened

Event names are usually phrased in the past tense or completed state, for example:

- `TodoItemAdded`.
- `RegistrationCompleted`.
- `OrderStatusChanged`.
- `ProfileUpdated`.

Names like `AddTodo` or `CompleteRegistration` are easily mistaken for commands requesting an action. A command asks the system to do something; an event announces that something has happened. Distinguishing the two concepts prevents subscribers from accidentally treating notifications as commands.

### Not emitting events when state did not change

If a user marks a task completed when it is already completed, the Model may skip emitting a new event. Emitting notifications only on actual changes reduces unnecessary renders and prevents cascading reactions.

However, this decision must be consistent with the contract. Some systems may emit an event for every request, even if state did not change, when the event represents command execution rather than state transition. In that case, event names and semantics must reflect this accurately.

## 7. Direct Observer and Publish–Subscribe

Observer and publish–subscribe are related, yet not identical.

| Aspect | Direct Observer | Publish–Subscribe |
|---|---|---|
| Relationship | Publisher usually maintains a list of observers or listeners | Publisher sends to a topic/channel; subscribers register by channel |
| Indirection | Usually invokes callbacks directly | Usually involves an event bus, broker, or dispatcher |
| Typical scope | Objects within the same application or process | Can span multiple modules, processes, or services |
| Delivery timing | Usually synchronous at emission time | Can be synchronous or asynchronous, depending on mechanism |
| Operations | Simple when subscriber count and scope are small | May require managing retries, persistence, ordering, and monitoring |

For example, a Model directly calling View listeners is Observer. A registration service publishing `RegistrationCompleted` onto an event bus while a notification service and an analytics service subscribe to the topic is publish–subscribe.

Merely having a `subscribe()` method does not mean the system has a message broker. Clearly distinguish in-memory listeners from networked event delivery mechanisms.

In Java, `PropertyChangeSupport` can help emit notifications when properties change without writing the entire listener list by hand. Spring applications also provide an application event mechanism so components in the same application context can exchange events. Check the synchronous/asynchronous semantics and listener lifecycle of the tool being used before adopting it. The legacy `java.util.Observable` and `java.util.Observer` classes have been deprecated since Java 9; for new code, prefer explicit listener APIs or appropriate framework event mechanisms.

### Application event bus

An event bus can help multiple modules receive notifications without the publisher holding references to each subscriber. However, an event bus also introduces additional questions:

- Are events processed immediately or queued?
- If a subscriber fails, is it retried?
- Is ordering guaranteed?
- Are events persisted durably?
- How is duplicate processing prevented?
- How is a single event traced across multiple handlers?

For small applications, direct Observer is usually easier to understand and sufficient. When communication between independent modules or distributed services is needed, consider an appropriate event bus or broker.

## 8. Synchronous and Asynchronous Delivery

### Synchronous notification

With synchronous notification, the publisher invokes observer callbacks directly on the thread emitting the event. When the publish method returns, all callbacks have finished executing (unless a callback launches other work itself).

Advantages:

- Execution flow is easy to trace.
- Views can update immediately.
- No separate queue or dispatch mechanism is needed.
- Callback errors can be detected immediately at the emission site, if the contract allows propagating errors.

Limitations:

- Slow subscribers slow down the publisher.
- Callbacks can block the UI thread.
- A failing subscriber can affect subsequent subscribers.
- Callbacks can call back into the Model and cause nested updates.

Synchronous notification fits desktop applications or small components when handlers are lightweight and thread conventions are clear.

### Asynchronous notification

With asynchronous notification, the publisher submits events to a queue or scheduler. Subscribers process them later on another thread or at an appropriate time.

Advantages:

- The publisher does not wait for long subscriber work.
- Processing load can be decoupled across components.
- Useful when subscribers perform background tasks.

Limitations:

- Views may not update immediately.
- Events can arrive late or out of order if the system does not guarantee ordering.
- Requires handling errors, retries, cancellation, and pending states.
- Subscribers may receive an event older than current state.

In desktop UIs, widget updates usually must be marshaled back to the UI thread. For example, a background task can receive new data and schedule a UI update callback using Swing or JavaFX mechanisms. Never update widgets directly from a worker thread when the framework requires UI-thread execution.

### Thread safety

A thread-safe listener list does not mean the Model's state is thread-safe. For example, `CopyOnWriteArrayList` can make subscribing, unsubscribing, and iterating listeners safe in some scenarios, yet it does not automatically protect the task list or the Model's update rules.

Choose and document one policy:

- All Model operations run on a single UI thread.
- The Model uses locks or synchronization to protect state.
- Commands are serialized through an executor.
- Events are processed on a separate scheduler while UI updates are marshaled back to the UI thread.

Events should carry immutable data so subscribers never read an object undergoing concurrent modification.

## 9. Common Mistakes and How to Prevent Them

### Failing to unsubscribe

The publisher holds a reference to a listener after the View has closed. Store the subscription and close it in the lifecycle hook.

### Subscribing multiple times

A View re-subscribes on every render or every entry to the same screen. Establish a single registration point and test callback invocation counts.

### Emitting notifications while state is inconsistent

The Model emits an event midway through updating multiple fields. Subscribers read half-old, half-new state. Complete the state transition before emitting notifications, or emit only after transaction commit if the event represents a persisted change.

### Subscribers mutating shared data

A View modifies a collection passed out by the Model. Send immutable snapshots or read-only DTOs.

### Callbacks causing nested updates

An observer receives an event and calls back into the Model to mutate state, causing a new event to fire inside the old callback. This can create loops or confusing state. Views should focus on rendering; if a new command needs to be issued, route it through the Controller or an intentional coordinator.

### One failing subscriber disrupting others

With synchronous callbacks, an exception from one observer can stop later observers from receiving notifications if the publisher has no error-handling policy. Decide explicitly: fail fast and report, log and continue, or dispatch through a mechanism with error isolation. Never silently swallow all errors.

### Updating the UI from the wrong thread

An event arrives on a worker thread, yet the callback mutates widgets directly. Marshal rendering onto the UI thread according to the framework.

### Emitting too many events

One operation updating multiple fields may fire multiple consecutive events and cause repeated View renders. Combine changes into an atomic operation, emit a single summary event, or apply batching/coalescing where appropriate.

## 10. Observer in Request–Response Web Applications

Note that Observer in interactive MVC does not automatically mean the browser will receive notifications from a server-side Model.

In traditional server-side rendering applications:

1. The browser sends an HTTP request.
2. The Controller calls the application service.
3. The Model or domain is updated.
4. The Controller receives the result and returns HTML.
5. The request ends.

The HTML View produced for that request is usually no longer a live object in memory subscribing directly to the Model. The next request can construct a new View from current state.

Therefore, direct Observer is especially suited to applications with long-lived Views in the same process, such as desktop applications, interactive tools, or certain frontend state-management architectures.

If the browser needs updates when server-side data changes without waiting for the user to send a new request, a real-time communication channel is required:

- Server-Sent Events (SSE) for unidirectional event streams from server to browser.
- WebSocket for continuous bidirectional communication.
- Polling or long polling in appropriate situations.

Here, Observer or an event bus can be used inside the server to detect changes; a separate adapter converts events into SSE/WebSocket messages. The browser receives messages and updates frontend state. Do not pass direct references to server-side Model objects to the browser.

### Example update flow via SSE

    Browser
       |
       | GET /events (open connection)
       v
    SSE Endpoint
       ^
       | convert event to message
       |
    Server Event Adapter
       ^
       | subscribe
       |
    Application Event Publisher
       ^
       |
    Use Case / Domain

The diagram shows one way to organize this. In broker-based systems, the adapter can subscribe to a topic instead of an in-memory listener. Connection authentication, event viewing permissions, reconnection, event IDs, and handling duplicate or missed data must be designed.

## 11. Testing Observer and Interactive MVC Flows

Tests should verify contract behavior rather than depending on how internal listener lists are stored.

### Cases to test

| Scenario | Expected Outcome |
|---|---|
| Subscribe an observer then add a task | Observer receives one event with the new snapshot |
| Two observers subscribe concurrently | Both receive notifications per contract |
| Unsubscribe before mutating Model | Unsubscribed observer receives no subsequent events |
| Unsubscribe twice | No unexpected contract error is thrown |
| Submit blank title | Model rejects and emits no change event |
| Mark an already-completed item a second time | No event emitted if state did not change per example policy |
| Observer receives event | Snapshot list cannot be mutated |
| View closes | Subscription is closed and View no longer receives events |

### Unit test example

    @Test
    void notifiesObserverAfterAddingAnItem() {
        TodoModel model = new TodoModel();
        List<TodoChanged> received = new ArrayList<>();

        try (Subscription subscription = model.subscribe(received::add)) {
            model.add("Read MVC docs");

            assertEquals(1, received.size());
            assertEquals(
                    List.of(new TodoItem("Read MVC docs", false)),
                    received.get(0).items());
        }
    }

    @Test
    void doesNotNotifyAfterUnsubscribe() {
        TodoModel model = new TodoModel();
        List<TodoChanged> received = new ArrayList<>();

        Subscription subscription = model.subscribe(received::add);
        subscription.close();

        model.add("Test observer");

        assertTrue(received.isEmpty());
    }

    @Test
    void rejectsBlankTitleWithoutPublishingChange() {
        TodoModel model = new TodoModel();
        List<TodoChanged> received = new ArrayList<>();

        try (Subscription subscription = model.subscribe(received::add)) {
            assertThrows(
                    IllegalArgumentException.class,
                    () -> model.add("   "));

            assertTrue(received.isEmpty());
            assertTrue(model.snapshot().isEmpty());
        }
    }

The example shows how to test the publisher. In a real test suite, close all subscriptions after each test ends to prevent lingering listeners if a Model is shared. For timed or asynchronous tests, use synchronization waits with timeouts rather than arbitrary sleeps.

### Integration testing with View and Controller

Beyond Model unit tests, you can test:

- When the user interacts with the View, the Controller calls the right behavior.
- When the Model emits an event, the View renders the new data.
- When the View is closed or unmounted, the listener is no longer invoked.
- Events arriving from worker threads are marshaled onto the UI thread.
- An event does not trigger unexpected update loops.

There is no need to re-test all business rules inside Observer tests. Those rules belong to Model or application service unit tests; UI tests focus on receiving notifications and reflecting state.

## 12. Process for Designing a Subscription Mechanism

When adding Observer to an MVC application, follow this sequence:

1. Identify which state changes and which components genuinely need to know.
2. Identify the publisher owning the change; do not turn every class into an event source.
3. Define small, meaningful events carrying only necessary data.
4. Design `subscribe()` to return a closeable `Subscription`.
5. Specify clearly whether initial state is replayed.
6. Choose synchronous or asynchronous delivery and document threading policy.
7. Subscribe when the View is ready; unsubscribe when the View ends its lifecycle.
8. Define how observer exceptions and nested updates are handled.
9. Test emitting events, receiving events, unsubscribing, and edge cases.
10. When cross-network or multi-process communication is needed, evaluate an event bus, SSE, or WebSocket instead of arbitrarily stretching in-memory listeners.

## Conclusion

Observer provides a mechanism for the Model to notify subscribed components of changes. In interactive MVC, Views can subscribe at initialization, render initial state, receive events to update the UI, and unsubscribe at the end of their lifecycle. The Controller continues processing user commands and coordinating application behavior.

Good design clarifies event contracts, immutable data, subscription lifecycles, sync/async policies, and error handling. In request–response web applications, HTML Views usually exist for only one request; real-time browser updates require a channel such as SSE or WebSocket. Choosing mechanisms based on actual component lifecycles and boundaries reduces coupling and improves testability.
