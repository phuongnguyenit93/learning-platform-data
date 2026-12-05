# ProgressView, StatusBarView, and Task Status

A useful terminal interface needs to let users know what a task is doing, how far along it is, and what state the application is currently in. Spring Shell 3.x provides `ProgressView` for displaying progress and `StatusBarView` for displaying status items horizontally.

These two views serve different purposes. `ProgressView` changes as a task progresses; `StatusBarView` typically sits at the bottom of the UI and displays general information such as environment, connectivity, session state, or keyboard shortcuts. The business state of a task must still be managed in a service or task model; views simply reflect that state to the user.

This lesson uses the Spring Shell 3.3.x API in the `org.springframework.shell.component.view.control` and `org.springframework.shell.component.view.event` packages.

## 1. Distinguishing Task Progress from Application Status

Progress indicates how far an operation has advanced. Application status indicates the conditions of the current environment or session. Do not cram every piece of information into a single progress bar.

| Information | Example | Suitable View |
|---|---|---|
| Progress of a task | Imported 70/100 files | `ProgressView` |
| Active phase | Validating data | `ProgressView` with description or text item |
| Environment status | `ENV: staging` | `StatusBarView` |
| Current connection | `DB: connected` | `StatusBarView` |
| Current task | `IMPORT: running` | `StatusBarView` |
| Help shortcut | `F1: Help` | `StatusBarView.StatusItem` with action and hotkey |

Example terminal screen:

```text
┌──────────────────────────────────────────────────────────┐
│                    IMPORT USERS                          │
├──────────────────────────────────────────────────────────┤
│ Importing data from users.csv                            │
│ [==============================------] 75%                │
│ Processed 750 / 1000 records                             │
├──────────────────────────────────────────────────────────┤
│ ENV: staging | DB: connected | TASK: running | F1: Help  │
└──────────────────────────────────────────────────────────┘
```

`ProgressView` renders the progress section inside the content area. `StatusBarView` displays status items along the bottom edge. When the task finishes, the progress view can stop while the status bar retains environment and session details.

## 2. How Does `ProgressView` Work?

`ProgressView` is a `BoxView` specialized for displaying progress information. It uses `ProgressState` to track runtime state, including:

- `tickStart`: starting tick value.
- `tickEnd`: ending tick value.
- `tickValue`: current tick.
- `running`: whether the task/progress is currently running or stopped.
- `startTime`: start timestamp in milliseconds.
- `updateTime`: most recent update timestamp in milliseconds.

`ProgressView` comes with three built-in items:

- `text`: displays the progress description.
- `spinner`: displays an indicator that work is active.
- `percent`: displays the completion percentage.

The default constructor creates a tick range from `0` to `100` using these default items. You can start the runtime logic with `start()` and stop it with `stop()`.

```java
import org.springframework.shell.component.view.control.ProgressView;

ProgressView progressView = new ProgressView();
progressView.setDescription("Syncing data...");
progressView.start();
```

Calling `start()` on an already running progress view does not start a second runtime loop. Call `stop()` to halt the runtime logic when the task ends or when active status no longer needs to be shown.

## 3. Updating Progress Values

Two commonly used methods for updating ticks:

- `setTickValue(value)`: sets the current tick to a specific value.
- `tickAdvance(count)`: increases or decreases the current tick by the given delta.

`setTickValue()` clamps the value within the progress view's range. Values below `tickStart` are clamped to the lower bound; values above `tickEnd` are clamped to the upper bound. `tickAdvance()` also accepts negative numbers to step backward.

Example with a task totaling 200 steps:

```java
import org.springframework.shell.component.view.control.ProgressView;

ProgressView progressView = new ProgressView();
progressView.setDescription("Processing records...");
progressView.start();

int completed = 80;
int total = 200;
int percent = (int) (completed * 100L / total);

progressView.setTickValue(percent);
```

When `completed` is `80`, the tick is set to `40`. If each iteration finishes one step, you can use `tickAdvance(1)` instead of manually computing percentages, provided the tick range matches the actual step count.

Do not display a percentage if the total amount of work is unknown. A fake progress indicator sitting at `80%` indefinitely is misleading. For tasks with an unknown total, use text and a spinner without percentage.

## 4. Customizing ProgressView Items

You can specify items and alignment via `ProgressViewItem`. Built-in factories include `ofText(...)`, `ofSpinner(...)`, and `ofPercent(...)`.

Example progress view with description, spinner, and percentage:

```java
import org.springframework.shell.component.view.control.ProgressView;
import org.springframework.shell.component.view.control.ProgressView.ProgressViewItem;
import org.springframework.shell.geom.HorizontalAlign;

ProgressView progressView = new ProgressView(
        ProgressViewItem.ofText(24, HorizontalAlign.LEFT),
        ProgressViewItem.ofSpinner(3, HorizontalAlign.LEFT),
        ProgressViewItem.ofPercent(6, HorizontalAlign.RIGHT));

progressView.setDescription("Downloading artifact...");
progressView.start();
```

In this example, the description and spinner are left-aligned; the percentage is right-aligned. Size parameters allocate horizontal space for each item when the view draws.

For a task with an unknown step count, omit the percent item:

```java
import org.springframework.shell.component.view.control.ProgressView;
import org.springframework.shell.component.view.control.ProgressView.ProgressViewItem;
import org.springframework.shell.geom.HorizontalAlign;

ProgressView progressView = new ProgressView(
        ProgressViewItem.ofText(28, HorizontalAlign.LEFT),
        ProgressViewItem.ofSpinner(3, HorizontalAlign.LEFT));

progressView.setDescription("Waiting for service response...");
progressView.start();
```

The spinner shows that work is still active; the text describes the current step. There is no need to show an estimated percentage without a reliable basis.

## 5. Modeling Task State Independently of ProgressView

`ProgressView` is a presentation component. It does not replace a task model or service-level business state. Store task state using a dedicated enum and snapshot record.

```java
enum TaskState {
    QUEUED,
    RUNNING,
    SUCCEEDED,
    FAILED,
    CANCELLED
}

record TaskProgress(
        String taskId,
        TaskState state,
        long completed,
        long total,
        String description) {

    int percent() {
        if (total <= 0) {
            return -1;
        }
        return (int) Math.min(100, completed * 100L / total);
    }
}
```

By convention, `percent() == -1` means the total step count is undetermined. Each state has a distinct meaning:

| State | Meaning | Suggested Display |
|---|---|---|
| `QUEUED` | Waiting for a worker | `Waiting...` |
| `RUNNING` | Executing | Spinner and progress if total is known |
| `SUCCEEDED` | Completed successfully | `Completed` and 100% if total is known |
| `FAILED` | Task failed | `Failed` with a safe message |
| `CANCELLED` | Task was cancelled | `Cancelled` and completed step count |

Typical state flow:

```text
QUEUED ──> RUNNING ──> SUCCEEDED
                  ├──> FAILED
                  └──> CANCELLED
```

Only the worker or service owning the task should drive state transitions. The view receives snapshots and renders them. This ensures other commands, logs, and tests observe one consistent state.

## 6. Decoupling Background Tasks from the UI Loop

Do not run a long synchronous task directly on the thread driving the terminal UI. If the UI thread is blocked by file I/O, uploads, or long database queries, the event loop cannot process input or repaint the screen smoothly.

Split the architecture into three parts:

1. **Worker/service:** executes the work and emits progress snapshots.
2. **EventLoop:** receives messages and coordinates state updates/redraws.
3. **View:** receives snapshots and updates `ProgressView` or `StatusBarView`.

Spring Shell 3.x provides `EventLoop` to dispatch events within the component lifecycle. The API provides `dispatch(Message<?>)`, `dispatch(Publisher<Message<?>>)`, and `events()`. `EventLoop` also provides `onDestroy(Disposable)` to release subscriptions when the event loop finishes.

## 7. Sending Progress Snapshots via EventLoop

A worker can send a `TaskProgress` into the event loop wrapped as a Spring `Message`. Use `MessageBuilder` to construct the message:

```java
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.shell.component.view.event.EventLoop;

void publishProgress(EventLoop eventLoop, TaskProgress progress) {
    eventLoop.dispatch(MessageBuilder.withPayload(progress).build());
}
```

The worker calls `publishProgress(...)` on meaningful milestones, such as after each processed file or batch. There is no need to emit a message for every byte or tight loop iteration if doing so forces overly frequent redraws.

A view extending `ProgressView` can listen for `TaskProgress` messages and update its display:

```java
import org.springframework.messaging.Message;
import org.springframework.shell.component.view.control.ProgressView;
import org.springframework.shell.component.view.event.EventLoop;
import reactor.core.Disposable;

class TaskProgressView extends ProgressView {

    private final String taskId;

    TaskProgressView(String taskId) {
        this.taskId = taskId;
    }

    void bind(EventLoop eventLoop) {
        Disposable subscription = eventLoop.events()
                .map(Message::getPayload)
                .ofType(TaskProgress.class)
                .filter(progress -> taskId.equals(progress.taskId()))
                .subscribe(this::applyProgress);

        onDestroy(subscription);
    }

    private void applyProgress(TaskProgress progress) {
        setDescription(progress.description());

        if (progress.total() > 0) {
            setTickValue(progress.percent());
        }

        if (progress.state() == TaskState.RUNNING) {
            start();
        }
        else {
            stop();
        }
    }
}
```

Key points:

- `taskId` filters messages so the view does not pick up progress from other tasks.
- `ProgressView` is updated only when the view receives a snapshot from the event loop.
- `onDestroy(subscription)` registers cleanup so the subscription does not outlive the view lifecycle.
- Once the state is no longer `RUNNING`, call `stop()` to halt the progress view's runtime logic.

`EventLoop` is the event coordination point; the underlying implementation controls how messages are processed. Push updates through the UI's event loop rather than letting workers mutate screen structures directly. If an application has multiple views or tasks, each view should filter by task ID or appropriate message type.

## 8. Example Worker Emitting Per-File Progress

Importing data from multiple files has a known step count. The worker can emit `QUEUED`, `RUNNING`, and then a terminal state:

```java
import java.util.concurrent.Executor;
import java.nio.file.Path;
import java.util.List;

import org.slf4j.Logger;
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.shell.component.view.event.EventLoop;

class ImportWorker {

    private final Executor executor;
    private final Logger log;

    ImportWorker(Executor executor, Logger log) {
        this.executor = executor;
        this.log = log;
    }

    void submit(
            String taskId,
            List<Path> files,
            EventLoop eventLoop,
            ImportService importService) {

        publish(eventLoop, new TaskProgress(
                taskId, TaskState.QUEUED, 0, files.size(), "Waiting to import data"));

        executor.execute(() -> {
            long completed = 0;
            try {
                publish(eventLoop, new TaskProgress(
                        taskId, TaskState.RUNNING, completed, files.size(), "Starting data import"));

                for (Path file : files) {
                    importService.importFile(file);
                    completed++;
                    publish(eventLoop, new TaskProgress(
                            taskId,
                            TaskState.RUNNING,
                            completed,
                            files.size(),
                            "Processed " + completed + "/" + files.size() + " files"));
                }

                publish(eventLoop, new TaskProgress(
                        taskId, TaskState.SUCCEEDED, completed, files.size(), "Data import completed"));
            }
            catch (Exception exception) {
                log.error("Import task failed. taskId={}", taskId, exception);
                publish(eventLoop, new TaskProgress(
                        taskId,
                        TaskState.FAILED,
                        completed,
                        files.size(),
                        "Unable to import data. Task ID: " + taskId));
            }
        });
    }

    private void publish(EventLoop eventLoop, TaskProgress progress) {
        eventLoop.dispatch(MessageBuilder.withPayload(progress).build());
    }
}
```

In this example, `executor`, `log`, and `ImportService` are dependencies of the worker. The executor should be managed by Spring or a clearly defined owner; do not spawn a new thread for each progress update. The worker logs full exceptions for diagnostics while the view displays only a safe message.

For an empty file list, do not divide by `files.size()` to compute percentages. Handle the zero-file case before launching the worker, or report completion with a total of `0` according to your convention.

## 9. Indeterminate Progress When Total Work Is Unknown

Not every task knows its total step count in advance—for example, waiting for a server response, syncing a stream, or awaiting a remote job. In those cases, use text and a spinner without displaying a percentage.

```java
import org.springframework.shell.component.view.control.ProgressView;
import org.springframework.shell.component.view.control.ProgressView.ProgressViewItem;
import org.springframework.shell.geom.HorizontalAlign;

ProgressView progressView = new ProgressView(
        ProgressViewItem.ofText(32, HorizontalAlign.LEFT),
        ProgressViewItem.ofSpinner(3, HorizontalAlign.LEFT));

progressView.setDescription("Waiting for server processing...");
progressView.start();
```

When the final result arrives, stop the spinner and update the description to indicate success or failure. If the total step count becomes known later, you can switch to a progress view with a percent item or swap in a new view suited to the task type.

## 10. Tracking Timing and ProgressView Events

`ProgressView.getState()` returns the current `ProgressState`. This record contains `startTime` and `updateTime` in milliseconds, in addition to tick values and the `running` flag.

The progress view also emits events:

- `ProgressViewStartEvent`: progress tracking started.
- `ProgressViewStateChangeEvent`: progress state changed.
- `ProgressViewEndEvent`: progress tracking ended.

These events are useful when another view needs to react to progress changes, such as updating secondary content or recording completion time. Use `EventLoop.viewEvents(...)` to receive typed events filtered by view.

Do not use `updateTime` as the business completion timestamp. It records when the progress view was last updated. Official start and end timestamps should be persisted by the task service in the task model or audit record.

## 11. `StatusBarView` Displays General Status

`StatusBarView` extends `BoxView` and displays `StatusItem` entries horizontally. Each item has a title; an item can also have a `Runnable` action and a hotkey.

Example:

```java
import java.util.List;

import org.springframework.shell.component.view.control.StatusBarView;
import org.springframework.shell.component.view.event.KeyEvent;

StatusBarView statusBar = new StatusBarView(List.of(
        StatusBarView.StatusItem.of("ENV: staging"),
        StatusBarView.StatusItem.of("DB: connected"),
        StatusBarView.StatusItem.of("TASK: idle"),
        StatusBarView.StatusItem.of("F1: Help", this::showHelp, KeyEvent.Key.f1)
));
```

In this example, the first three items merely display status. The last item invokes `showHelp()` when selected and binds the F1 key. An item's action is a `Runnable`, and the hotkey is passed as an integer constant from `KeyEvent.Key`.

`StatusBarView` emits `StatusBarViewOpenSelectedItemEvent` when an item is requested to open. The event exposes `args().item()` to retrieve the corresponding `StatusItem`. When only a simple action is needed, attaching a `Runnable` directly to the item is usually sufficient.

## 12. Updating StatusBarView When Status Changes

A `StatusItem`'s title is supplied when the item is created. When status changes, build a new list of items and call `setItems(...)`:

```java
void refreshStatusBar(
        StatusBarView statusBar,
        String environment,
        boolean databaseConnected,
        TaskState taskState) {

    statusBar.setItems(List.of(
            StatusBarView.StatusItem.of("ENV: " + environment),
            StatusBarView.StatusItem.of(
                    "DB: " + (databaseConnected ? "connected" : "disconnected")),
            StatusBarView.StatusItem.of("TASK: " + taskState),
            StatusBarView.StatusItem.of("F1: Help", this::showHelp, KeyEvent.Key.f1)
    ));
}
```

Perform status bar updates on the UI coordination thread or via the event loop. Avoid letting background workers mutate views directly while the terminal is rendering. Also avoid rebuilding the status bar on every progress tick; update it only when a general status genuinely changes.

## 13. Combining StatusBarView into AppView

`AppView` is an application-level terminal layout managing the main content area, menu bar, status bar, and modal system. Its constructor takes three views: `main`, `menuBar`, and `statusBar`.

```java
import org.springframework.shell.component.view.control.AppView;
import org.springframework.shell.component.view.control.StatusBarView;

StatusBarView statusBar = new StatusBarView();

// mainView and menuBarView have already been created using views suited to the application.
AppView appView = new AppView(mainView, menuBarView, statusBar);
appView.setStatusBarVisible(true);
```

`mainView` can be a content view such as `GridView`, `BoxView`, or another domain view. You can call `setStatusBarVisible(false)` to hide the status bar, or `toggleStatusBarVisibility()` to toggle visibility.

`AppView` evaluates hotkeys in the order of main view, menu bar, and then status bar. Avoid assigning the same key to operations with different meanings across multiple UI regions.

## 14. Designing State for Succeeded, Failed, and Cancelled Tasks

Never treat the progress bar as the sole source of truth for whether a task succeeded. A task might have processed 100% of items yet fail during the final commit step. Conversely, a task may be cancelled when only partially complete.

Maintain task state separately:

| Case | Progress | Task State | Status Bar |
|---|---|---|---|
| Running | Increases as work completes | `RUNNING` | `TASK: running` |
| Completed | 100% if total is known | `SUCCEEDED` | `TASK: succeeded` |
| Mid-run failure | Retains actual progress | `FAILED` | `TASK: failed` |
| User cancelled | Retains processed step count | `CANCELLED` | `TASK: cancelled` |
| Waiting for worker | No percentage yet | `QUEUED` | `TASK: queued` |

If the final step performs validation or a commit, mark `SUCCEEDED` only after that step succeeds. Do not set tick to 100 merely because the data-processing loop finished if the business work is not yet finalized.

When a task fails, the progress view can stop its spinner and show a brief message. Exception details and stack traces should be written to logs. The status bar can keep `TASK: failed` until the user dismisses the notice or launches a new task.

## 15. Multiple Concurrent Tasks and Overly Frequent Updates

One `ProgressView` typically represents one task or primary phase. If the application runs multiple tasks in parallel, choose one of these approaches:

- Display the progress of the currently selected task; show the count of remaining tasks in the status bar.
- Use a list or table to display multiple task snapshots, each row showing its own status.
- Open a details view for the selected task where `ProgressView` shows that task's progress.

Each task needs a unique ID so messages do not update the wrong progress view. If a worker emits too many updates, batch them or emit only when the percentage changes. This reduces message volume and redraw frequency while keeping displayed information useful.

Do not assume `ProgressView` manages a multi-task queue or synchronizes workers by itself. Task registries, concurrency limits, and per-task states are the application's responsibility.

## 16. View Lifecycle and Resource Cleanup

A view can register subscriptions to receive messages from `EventLoop`. When the view is no longer used, dispose of its subscriptions to avoid retaining references to the view or continuing to handle events.

`AbstractView.onDestroy(Disposable)` registers a subscription to be disposed when the view is destroyed. `AbstractView.destroy()` clears running view state so the view can be garbage collected.

For tasks using executors:

- Application/service executors should follow the lifecycle of the bean that owns them.
- Do not shut down a shared executor simply because one progress view finished.
- When a command is cancelled, propagate a cancellation signal to the worker if supported by the business operation.
- When a task ends, emit a terminal state (`SUCCEEDED`, `FAILED`, or `CANCELLED`) and stop the progress runtime logic.
- When a view closes, dispose of subscriptions and prevent stale messages from updating a new view.

If a task must continue running after the user leaves the view, the task service must live independently of the view. A newly opened view can fetch the current task snapshot from the task registry and continue displaying it.

## 17. Testing ProgressView and StatusBarView

Tests should cover both progress data and UI lifecycle:

| Scenario | What to Verify |
|---|---|
| Default progress | Tick range is 0–100 and includes text, spinner, and percent |
| `setTickValue(-1)` | Value is clamped to the lower bound |
| `setTickValue(150)` | Value is clamped to the upper bound |
| `tickAdvance()` | Tick changes by count, including negative counts |
| `start()` and `stop()` | Runtime logic starts and stops at the right time |
| Unknown total steps | Uses text/spinner without showing a fake percentage |
| Worker emits snapshot | View only accepts messages with matching task ID |
| Task succeeds | Task state is `SUCCEEDED` and progress completes per convention |
| Task fails | Retains actual progress, shows a safe error, and stops spinner |
| Task cancelled | State is `CANCELLED`, not falsely marked succeeded |
| Select StatusItem | Runnable executes properly |
| F1 hotkey | Help action is invoked |
| View destroyed | Subscriptions are disposed |

Unit tests for the task model should verify state transitions and percentage math. Integration tests with the terminal test harness can verify keys, status bar actions, and view output. Do not verify terminal snapshots alone; ensure the task service is not marked succeeded when a worker throws an exception.

## 18. Practice Exercise

Build a data import screen containing a `ProgressView` in the content area and a `StatusBarView` at the bottom of the application.

Requirements:

1. A task importing 100 files runs on a background executor.
2. Each completed file emits a `TaskProgress` snapshot containing task ID, completed, total, state, and description.
3. `ProgressView` displays a spinner, description, and percentage based on the number of imported files.
4. `StatusBarView` displays environment, database status, task status, and the F1 help key.
5. When the task succeeds, the status bar switches to `TASK: succeeded`.
6. When a file fails, the status bar switches to `TASK: failed`; logs retain the full exception.
7. Add a cancel option and ensure the worker receives the cancellation signal.
8. When the view closes, subscriptions are disposed; the task service continues managing the task according to the chosen policy.
9. Test the unknown-total case using a progress view with only text/spinner.
10. Test multiple task IDs to ensure the wrong view is never updated.

**Deliverables:** task model, worker/service, `ProgressView`, `StatusBarView`, `AppView` configuration, state diagram, and test results for success/failure/cancellation.

## 19. Pre-Release Progress UI Checklist

- [ ] `ProgressView` reflects only the progress of the task model.
- [ ] Task state is managed independently of the view.
- [ ] Total step count is known before displaying percentage.
- [ ] Indeterminate tasks use text/spinner.
- [ ] `setTickValue()` and `tickAdvance()` stay within the configured tick range.
- [ ] Workers run in the background without blocking the event loop.
- [ ] Progress updates are dispatched through the UI's event loop.
- [ ] Messages are filtered by task ID.
- [ ] `StatusBarView` displays only general status and essential shortcuts.
- [ ] Status item actions/hotkeys are tested.
- [ ] Tasks transition to `SUCCEEDED` only after business work is finalized.
- [ ] Failures and cancellations have distinct states.
- [ ] Subscriptions are disposed when views are destroyed.
- [ ] Executors are closed by their owning components.
- [ ] Tested long-running tasks, concurrent tasks, and failure cases.

## References

- [Spring Shell 3.3 API — `ProgressView`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/ProgressView.html)
- [Spring Shell 3.3 API — `ProgressView.ProgressState`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/ProgressView.ProgressState.html)
- [Spring Shell 3.3 API — `ProgressView.ProgressViewItem`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/ProgressView.ProgressViewItem.html)
- [Spring Shell 3.3 API — `ProgressView.ProgressViewStateChangeEvent`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/ProgressView.ProgressViewStateChangeEvent.html)
- [Spring Shell 3.3 API — `StatusBarView`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/StatusBarView.html)
- [Spring Shell 3.3 API — `StatusBarView.StatusItem`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/StatusBarView.StatusItem.html)
- [Spring Shell 3.3 API — `StatusBarViewOpenSelectedItemEvent`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/StatusBarView.StatusBarViewOpenSelectedItemEvent.html)
- [Spring Shell 3.3 API — `AppView`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/AppView.html)
- [Spring Shell 3.3 API — `EventLoop`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/event/EventLoop.html)
- [Spring Shell 3.3 API — `AbstractView`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/AbstractView.html)
- [Spring Shell 3.3 API — `KeyEvent.Key`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/event/KeyEvent.Key.html)
