# EventLoop and Event Processing Flow

A terminal UI application often has to handle multiple interaction sources at the same time: key presses, mouse actions, terminal signals, view-emitted events, and results from background tasks. If each component reads input and repaints the screen on its own, operations easily collide and lifecycles become hard to manage.

In Spring Shell 3.x, `EventLoop` is the event coordination hub within the terminal UI lifecycle. Events are represented as Spring `Message` objects flowing through Reactor `Flux` streams. The application can register listeners to receive events, push messages into the loop with `dispatch`, filter by event type or payload class, and clean up subscriptions when the loop ends.

## 1. What Problem Does EventLoop Solve?

`EventLoop` centralizes receiving and dispatching terminal UI events. It helps synchronize when component state is updated and when the screen is redrawn.

A deployment-progress monitoring application might receive the following events:

- The user presses `Ctrl+Q` to exit.
- The user presses arrow keys to select an item in a list.
- The user clicks the refresh button.
- The terminal sends a resize signal.
- A background task completes and returns new results.
- A view emits an event when selection or content state changes.

All of these sources can feed messages into the same event loop. Views and application logic register subscribers to process only the event types they care about.

`EventLoop` is not Spring Shell's command dispatcher. The command dispatcher parses and invokes CLI commands; the event loop handles interactions inside the currently displayed terminal UI.

## 2. Message as the Unit of Event Exchange

In Spring Shell 3.x, the event loop operates on Spring `Message<?>`. A message contains:

- Payload: the primary event data, such as a `KeyEvent`, `MouseEvent`, or an application-defined record.
- Headers: metadata such as event type, associated view, or priority.

Spring Shell provides `ShellMessageBuilder` to construct messages following Terminal UI conventions. Commonly used factories:

| API | Purpose |
|---|---|
| `ShellMessageBuilder.ofKeyEvent(event)` | Creates a message from a `KeyEvent` |
| `ShellMessageBuilder.ofMouseEvent(event)` | Creates a message from a `MouseEvent` |
| `ShellMessageBuilder.ofSignal(signal)` | Creates a signal message |
| `ShellMessageBuilder.ofRedraw()` | Creates a redraw request message |
| `ShellMessageBuilder.ofInterrupt()` | Creates a loop-interrupt request message |
| `ShellMessageBuilder.ofView(view, args)` | Creates a view-related message |
| `ShellMessageBuilder.withPayload(payload)` | Starts building a custom message |

For custom messages, call `setEventType(...)` to assign the event type before calling `build()`:

~~~java
Message<RefreshRequested> message =
        ShellMessageBuilder.withPayload(new RefreshRequested())
                .setEventType(EventLoop.Type.USER)
                .build();
~~~

`EventLoop.Type.USER` is reserved for application-defined events. Setting the type lets subscribers filter to the proper message category.

## 3. EventLoop Event Types

`EventLoop.Type` in Spring Shell 3.4.3 defines the following values:

| Type | Meaning |
|---|---|
| `KEY` | Keyboard event from the terminal |
| `MOUSE` | Mouse event from the terminal |
| `SIGNAL` | Signal sent from the terminal |
| `SYSTEM` | System event, such as a redraw request |
| `VIEW` | Event emitted by a view |
| `USER` | Custom event sent by the application |
| `TASK` | Event group for task processing; details depend on the processor used |

The type indicates the event category, while the payload carries the specific data. For example, two messages both having type `USER` can carry payloads `RefreshRequested` or `ImportFinished`.

Do not use type `USER` for every message just because it is easy to remember. Use `KEY`, `MOUSE`, `SIGNAL`, `SYSTEM`, or `VIEW` when an event belongs to those categories, and reserve `USER` for application domain events.

## 4. Obtaining EventLoop from TerminalUI

`TerminalUI` coordinates the terminal, event loop, and view tree. You can construct it directly with a JLine `Terminal`, configure the root view, and obtain the event loop:

~~~java
import org.jline.terminal.Terminal;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.control.View;
import org.springframework.shell.component.view.event.EventLoop;

public void runUi(Terminal terminal, View rootView) {
    TerminalUI ui = new TerminalUI(terminal);

    ui.configure(rootView);
    ui.setRoot(rootView, true);

    EventLoop eventLoop = ui.getEventLoop();
    // Register subscribers before running the loop.

    ui.run();
}
~~~

`ui.configure(rootView)` wires required integrations into the view, including the event loop, theme resolver, theme name, and `ViewService`. `setRoot(rootView, true)` attaches the root view and requests full-screen mode.

`ui.run()` is a blocking operation: it holds the current thread until the loop finishes. Therefore, register listeners and exit mechanisms before calling `run()`.

In a Spring Boot application, you can use the auto-configured `TerminalUIBuilder` to create the UI with all required services. Manual instantiation with `new TerminalUI(terminal)` is useful when you want to see every initialization step explicitly in examples.

## 5. Subscribing to All Messages or a Specific Group

`events()` returns a `Flux` of Spring `Message<?>` items. Subscribers only receive events emitted after subscribing:

~~~java
eventLoop.events()
        .subscribe(message -> {
            Object payload = message.getPayload();
            // Classify and handle the message.
        });
~~~

Usually, prefer strongly typed filtering methods instead of consuming every message:

| Method | Payload Type |
|---|---|
| `keyEvents()` | `KeyEvent` |
| `mouseEvents()` | `MouseEvent` |
| `signalEvents()` | `String` |
| `systemEvents()` | `String` |
| `viewEvents(MyViewEvent.class)` | Subtype of `ViewEvent` |
| `events(type, Payload.class)` | Payload of the specified class and matching event type |

For example, observing only key events:

~~~java
eventLoop.keyEvents()
        .subscribe(event -> {
            System.out.println("Key code: " + event.key());
            System.out.println("Raw data: " + event.data());
        });
~~~

Or receiving only an application-defined payload type:

~~~java
eventLoop.events(EventLoop.Type.USER, RefreshRequested.class)
        .subscribe(event -> {
            // Handle refresh request.
        });
~~~

These `Flux` streams continue emitting events until the subscription is disposed or the event loop ends. Without a subscriber, the logic inside `subscribe` will not execute.

## 6. Handling Keyboard Events

`KeyEvent` is a record containing the key code and raw terminal data. Useful members:

| Member | Role |
|---|---|
| `key()` | Key code value including modifier mask |
| `data()` | Raw data string |
| `getPlainKey()` | Key code with modifiers stripped |
| `hasCtrl()` | Checks for the Ctrl modifier |
| `isKey(int)` | Compares against a key code |

For example, registering `Ctrl+Q` to send an event-loop interrupt request:

~~~java
import org.springframework.shell.component.message.ShellMessageBuilder;
import org.springframework.shell.component.view.event.EventLoop;
import org.springframework.shell.component.view.event.KeyEvent;

eventLoop.keyEvents()
        .filter(event ->
                event.hasCtrl()
                        && event.getPlainKey() == KeyEvent.Key.q)
        .subscribe(event ->
                eventLoop.dispatch(ShellMessageBuilder.ofInterrupt()));
~~~

`KeyEvent.Key.q` is the constant for key `q`. Combining it with `hasCtrl()` distinguishes `Ctrl+Q` from the plain character `q`.

The snippet above only sends the loop interrupt message. For the application to shut down cleanly, ensure resources tied to views and the terminal are closed along with the application lifecycle.

## 7. Exiting TerminalUI with an Interrupt Message

Spring Shell documentation illustrates exiting the UI using `Ctrl+Q`. The event listener receives the key and dispatches `ShellMessageBuilder.ofInterrupt()` into the event loop:

~~~java
import org.jline.terminal.Terminal;
import org.springframework.shell.component.message.ShellMessageBuilder;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.control.View;
import org.springframework.shell.component.view.event.EventLoop;
import org.springframework.shell.component.view.event.KeyEvent;
import reactor.core.Disposable;

public void runUi(Terminal terminal, View rootView) {
    TerminalUI ui = new TerminalUI(terminal);
    ui.configure(rootView);
    ui.setRoot(rootView, true);

    EventLoop eventLoop = ui.getEventLoop();
    Disposable exitListener = eventLoop.keyEvents()
            .filter(event ->
                    event.hasCtrl()
                            && event.getPlainKey() == KeyEvent.Key.q)
            .subscribe(event ->
                    eventLoop.dispatch(ShellMessageBuilder.ofInterrupt()));
    eventLoop.onDestroy(exitListener);

    ui.run();
}
~~~

`ofInterrupt()` creates a special message requesting that the loop stop. Do not merely flip a boolean flag in a subscriber and wait for `ui.run()` to exit on its own; send the interrupt message using the framework's mechanism.

In production code, retain the `Disposable` returned by `subscribe()` and register it with `eventLoop.onDestroy(...)` as shown in the lifecycle section below.

## 8. Dispatching Messages into the Event Loop

`dispatch` has two overloads:

- `dispatch(Message<?>)`: sends a single message.
- `dispatch(Publisher<? extends Message<?>>)`: sends multiple messages from a publisher such as `Mono` or `Flux`.

Example sending a redraw message:

~~~java
eventLoop.dispatch(ShellMessageBuilder.ofRedraw());
~~~

Or sending a custom message:

~~~java
record RefreshRequested(String section) {}

eventLoop.dispatch(
        ShellMessageBuilder.withPayload(
                new RefreshRequested("deployments"))
                .setEventType(EventLoop.Type.USER)
                .build()
);
~~~

A subscriber can receive this message:

~~~java
eventLoop.events(EventLoop.Type.USER, RefreshRequested.class)
        .subscribe(request -> {
            // Update deployments section state.
            ui.redraw();
        });
~~~

`dispatch` is how you inject an event into the coordination stream. You do not need to invoke subscribers directly or notify each view manually about an application event.

## 9. View Events and Per-View Filtering

Views can emit specialized events, such as input text changing, a list item being selected, or a dialog closing. These events extend `ViewEvent`.

You can subscribe to all view events of a given type:

~~~java
eventLoop.viewEvents(MyViewEvent.class)
        .subscribe(event -> {
            // Handle events from views.
        });
~~~

If you only care about a specific view, pass that view to the filter:

~~~java
eventLoop.viewEvents(MyViewEvent.class, targetView)
        .subscribe(event -> {
            // Handle only events emitted by targetView.
        });
~~~

This filtering is useful when an application has multiple components emitting the same event type. A details-pane subscriber can receive events only from the details view instead of the entire UI tree.

## 10. Mouse Events

`mouseEvents()` returns a `Flux<MouseEvent>`. `MouseEvent` contains X/Y coordinates and JLine mouse event details.

~~~java
eventLoop.mouseEvents()
        .subscribe(event -> {
            // Read coordinates and mouse action type.
            // Translate into view action if needed.
        });
~~~

The terminal must support mouse reporting for the application to receive full mouse events. When deploying to terminals without mouse mode, keep equivalent keyboard navigation bindings so users can still operate the UI.

## 11. Sending Custom Events from the Application

`EventLoop.Type.USER` fits application-defined events. For instance, when a user clicks a refresh button, a view can dispatch `RefreshRequested`; a service loads the data and dispatches `RefreshCompleted`.

~~~java
record RefreshRequested(String section) {}
record RefreshCompleted(String section, int itemCount) {}
record RefreshFailed(String section, String reason) {}
~~~

Subscribe for results:

~~~java
eventLoop.events(EventLoop.Type.USER, RefreshCompleted.class)
        .subscribe(event -> {
            // Update item count in view.
            ui.redraw();
        });

eventLoop.events(EventLoop.Type.USER, RefreshFailed.class)
        .subscribe(event -> {
            // Display error on status bar.
            ui.redraw();
        });
~~~

When starting the request, dispatch the event:

~~~java
eventLoop.dispatch(
        ShellMessageBuilder.withPayload(
                new RefreshRequested("deployments"))
                .setEventType(EventLoop.Type.USER)
                .build()
);
~~~

Custom events establish a clean contract between parts of the UI. Payloads should carry only the data needed by subscribers, rather than embedding whole view objects or unrelated dependencies.

## 12. Handling Background Tasks Without Blocking the UI

Calling an API or reading data can take significant time. If executed directly inside an event-loop subscriber, the interface may freeze while waiting.

Run I/O on an appropriate scheduler and dispatch the result back to the event loop:

~~~java
import reactor.core.Disposable;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Disposable task = Mono.fromCallable(reportService::loadLatest)
        .subscribeOn(Schedulers.boundedElastic())
        .subscribe(
                report -> eventLoop.dispatch(
                        ShellMessageBuilder.withPayload(
                                new RefreshCompleted("reports", report.size()))
                                .setEventType(EventLoop.Type.USER)
                                .build()),
                error -> eventLoop.dispatch(
                        ShellMessageBuilder.withPayload(
                                new RefreshFailed("reports", error.getMessage()))
                                .setEventType(EventLoop.Type.USER)
                                .build())
        );

eventLoop.onDestroy(task);
~~~

Processing flow:

1. The event loop receives the refresh request.
2. The data-loading task executes on `boundedElastic`, avoiding blocking the UI thread during I/O.
3. Upon completion, the task dispatches `RefreshCompleted` or `RefreshFailed`.
4. The event-loop subscriber receives the outcome and updates view state.
5. `onDestroy(task)` registers the subscription so it is disposed when the event loop finishes.

`onDestroy` manages the subscription, whereas stopping an in-flight I/O operation depends on whether the data source supports cancellation. If a service calls an API or library without cancellation support, the application still needs timeouts and proper resource closing mechanisms.

## 13. EventLoopProcessor

`EventLoop.EventLoopProcessor` is a contract for processing messages before or during dispatch. A processor defines two methods:

| Method | Role |
|---|---|
| `canProcess(Message<?>)` | Determines whether the processor handles this message |
| `process(Message<?>)` | Processes the message and returns a `Flux` of one or more new messages |

If `canProcess` returns `true`, `process` is invoked to transform the message. This allows an incoming event to be normalized or expanded into subsequent events.

Spring Shell provides built-in processors such as:

- `AnimationEventLoopProcessor`: converts incoming messages into tick messages for animations.
- `TaskEventLoopProcessor`: processes task-related messages.

`DefaultEventLoop` is the default implementation and has a constructor accepting a list of `EventLoopProcessor` instances. Write a custom processor only when the application genuinely needs a shared event transformation pipeline. For straightforward single-screen logic, subscribers and `dispatch` are usually easier to read.

## 14. Subscription Management and Lifecycle

Every call to `subscribe()` returns a `Disposable`. If a subscription outlives its view or event loop, it can continue receiving events and holding references to objects that are no longer in use.

Register cleanup with the event loop:

~~~java
Disposable keySubscription = eventLoop.keyEvents()
        .subscribe(this::handleKey);

Disposable viewSubscription =
        eventLoop.viewEvents(MyViewEvent.class)
                .subscribe(this::handleViewEvent);

eventLoop.onDestroy(keySubscription);
eventLoop.onDestroy(viewSubscription);
~~~

When the event loop terminates, registered `Disposable` instances are disposed. For subscriptions that must stop early before the UI ends, call `dispose()` directly.

Rules to follow:

- Register subscribers after obtaining the event loop and before running the UI.
- Do not create new subscriptions on every redraw when an existing subscription is still active.
- Dispose listeners bound to a view when that view is destroyed.
- Keep long I/O work off interactive event handling.
- Define error-handling branches for long-lived Reactor streams.

## 15. Distinguishing Redraw, Interrupt, and Signal

These three messages serve different purposes:

| Message | Meaning |
|---|---|
| `ShellMessageBuilder.ofRedraw()` | Requests the UI to repaint the screen |
| `ShellMessageBuilder.ofInterrupt()` | Requests stopping the terminal UI loop |
| `ShellMessageBuilder.ofSignal(value)` | Injects a signal into the event loop |

`ui.redraw()` also requests a full-screen repaint by dispatching a message into the event loop. Prefer this high-level API when you already have a `TerminalUI` reference; use `ofRedraw()` when constructing a redraw message to send directly via the event loop.

Do not use interrupt merely to refresh the UI. Interrupt terminates the loop; redraw simply requests displaying the updated state.

## 16. Common Issues

| Symptom | Cause | Resolution |
|---|---|---|
| Subscriber receives no events | `subscribe()` was not called | Register subscribers before running the UI |
| Subscriber receives too many message types | Using `events()` without filtering | Use `keyEvents()`, `viewEvents()`, or `events(type, Class)` |
| Custom message is not received | Missing appropriate `EventLoop.Type` | Call `setEventType(EventLoop.Type.USER)` before `build()` |
| Subscriber receives wrong payload | Mismatched event type or class filter | Check event type and payload class when dispatching |
| UI does not exit on key press | Listener only sets a flag without sending interrupt | Dispatch `ShellMessageBuilder.ofInterrupt()` |
| UI freezes when calling a service | Synchronous I/O executed in subscriber | Use a Reactor scheduler or appropriate async mechanism |
| Listener runs after view is destroyed | Subscription not disposed | Register `Disposable` with `onDestroy` |
| Constant redrawing or flickering | Dispatching redraw too frequently | Batch state updates and redraw only when needed |
| Mouse events do not arrive | Terminal lacks or has not enabled mouse reporting | Check terminal capabilities and provide keyboard alternatives |
| Background thread mutates view directly | Results not coordinated through the event loop | Dispatch a result message and update views in a subscriber |

## 17. EventLoop Testing Checklist

Before releasing a terminal UI, verify:

1. Root view is configured via `ui.configure(view)` and registered via `ui.setRoot(...)`.
2. `ui.run()` starts the loop and holds the thread until exit is requested.
3. Key listeners receive expected `KeyEvent` instances and distinguish modifiers.
4. Mouse events arrive when the terminal supports mouse reporting.
5. `events(type, Payload.class)` receives only the matching type and payload.
6. Custom messages are dispatched and subscribers receive the right data.
7. Background tasks do not make the UI unresponsive.
8. Task failures are converted into messages for the view to display.
9. `Disposable` handles are disposed when the event loop ends.
10. Interrupt stops the UI; redraw only refreshes the screen.

## 18. Practice Exercise

Build a deployment-progress monitoring screen:

- Display the current status and count of completed tasks.
- Press `R` to request reloading data.
- Press `Ctrl+Q` to exit.
- While loading data, display an in-progress status.
- When the task finishes, send `RefreshCompleted` through the event loop and update the view.
- When the task fails, send `RefreshFailed` and display an error notice.

Requirements:

1. Create `TerminalUI`, configure the root view, and get `EventLoop`.
2. Subscribe to `keyEvents()` to handle `R` and `Ctrl+Q`.
3. Create records `RefreshRequested`, `RefreshCompleted`, and `RefreshFailed`.
4. Use `ShellMessageBuilder.withPayload(...).setEventType(USER).build()` to dispatch events.
5. Use `events(USER, Payload.class)` to receive results.
6. Execute data loading on an appropriate scheduler.
7. Register every `Disposable` via `eventLoop.onDestroy(...)`.
8. Test success, failure, exit behavior, and subscription disposal.

After this exercise, you should be able to explain why key events, task results, and redraw requests can all travel through the same event loop while still remaining cleanly separated by event type and payload class.

## References

- [Spring Shell 3.4.3 – EventLoop](https://docs.spring.io/spring-shell/reference/3.4/tui/events/eventloop.html)
- [Spring Shell 3.4.3 – Events](https://docs.spring.io/spring-shell/reference/3.4/tui/events/index.html)
- [Spring Shell 3.4.3 – Key Handling](https://docs.spring.io/spring-shell/reference/3.4/tui/events/key.html)
- [Spring Shell 3.4.3 – Mouse Handling](https://docs.spring.io/spring-shell/reference/3.4/tui/events/mouse.html)
- [Spring Shell 3.4.3 API – EventLoop](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/EventLoop.html)
- [Spring Shell 3.4.3 API – EventLoop.Type](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/EventLoop.Type.html)
- [Spring Shell 3.4.3 API – EventLoopProcessor](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/EventLoop.EventLoopProcessor.html)
- [Spring Shell 3.4.3 API – KeyEvent](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/KeyEvent.html)
- [Spring Shell 3.4.3 API – ShellMessageBuilder](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/message/ShellMessageBuilder.html)
- [Spring Shell 3.4.3 API – TerminalUI](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/TerminalUI.html)
- [Spring Shell 3.4.3 API – DefaultEventLoop](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/DefaultEventLoop.html)
