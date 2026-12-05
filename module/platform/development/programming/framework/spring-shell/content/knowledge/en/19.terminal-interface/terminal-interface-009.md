# Progress Reporting and Controlled Screen Updates

A command may need to read thousands of records, download large files, synchronize data, or wait on an external service. Without feedback while processing, users cannot easily tell whether the application is still working or has hung. If the command prints a new line for every small step, the terminal quickly fills up and becomes hard to follow.

Spring Shell can present progress in multiple ways. For simple tasks, a command updates a single status line using `PrintWriter`. For interactive terminal UIs, Terminal UI provides `ProgressView`, spinners, and events to display percentage and processing status. Whichever approach you choose, the command should update at a controlled cadence and conclude with a clear final message.

## Choosing a Notification Approach by Execution Environment

Before building a progress indicator, determine whether the command is running in an interactive terminal or being invoked from a script/CI.

| Environment | Appropriate Display | Reason |
| --- | --- | --- |
| Interactive terminal, simple task | Single-line update with `\r` and `flush()` | Users see progress without generating many lines of output |
| Interactive terminal, long or multi-step task | `ProgressView` in Terminal UI | Provides spinner, description, and percentage; screen is managed as a view |
| Script, CI, or redirected output | Print sparse progress milestones or only the final result | Avoid control characters that make logs hard to read |
| Total step count unknown | Spinner or "processing" status | Avoid displaying an unfounded percentage |

Progress should reflect actual completed work. If each record has widely varying processing cost, a percentage based on record count is only an estimate. In that case, display the stage name or processed count instead of creating the impression of an exact percentage.

## Updating a Single Line with `PrintWriter`

For commands that do not need a full-screen UI, you can overwrite the same line using the carriage return character `\r`. This character moves the cursor back to the start of the current line; `flush()` pushes buffered content to the terminal so users see it immediately.

Example helper updating by percentage:

```java
import java.io.PrintWriter;

public final class LineProgressReporter {

    private final PrintWriter writer;
    private final int total;
    private int lastPercent = -5;

    public LineProgressReporter(PrintWriter writer, int total) {
        if (total <= 0) {
            throw new IllegalArgumentException("total must be greater than 0");
        }
        this.writer = writer;
        this.total = total;
    }

    public void update(int completed) {
        int bounded = Math.max(0, Math.min(completed, total));
        int percent = (int) ((long) bounded * 100 / total);

        // Only update when increasing by at least 5 percentage points or upon completion.
        if (percent != 100 && percent - lastPercent < 5) {
            return;
        }

        writer.printf("\rProcessing: %3d%% (%d/%d)",
                percent, bounded, total);
        writer.flush();
        lastPercent = percent;
    }

    public void finish() {
        writer.println();
        writer.flush();
    }
}
```

The helper limits update frequency by writing only when the percentage increases by at least 5 points or when complete. With 10,000 records, the terminal does not have to redraw 10,000 times. `finish()` prints a newline before the result handler prints the final outcome, preventing the completion message from appending onto the progress line.

### Obtaining the Writer by Spring Shell Version

The context API providing the writer differs between the two major versions:

```java
// Spring Shell 3.4.x: get writer from CommandContext in a programmatic target.
PrintWriter writer = context.getTerminal().writer();

// Spring Shell 4.x
PrintWriter writer = context.outputWriter();
```

Pass the writer into the helper and update based on actual counts:

```java
import java.util.List;

import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Command(name = "data import", description = "Import data from source")
public String importData(CommandContext context) {
    List<ImportRecord> records = importService.loadPendingRecords();

    if (records.isEmpty()) {
        return "No data to import.";
    }

    LineProgressReporter progress =
            new LineProgressReporter(context.outputWriter(), records.size());

    int completed = 0;
    try {
        for (ImportRecord record : records) {
            importService.importOne(record);
            progress.update(++completed);
        }
    }
    finally {
        progress.finish();
    }

    return "Imported " + completed + " records.";
}
```

The snippet above uses Spring Shell 4.x's `CommandContext`. In 3.4.x, `getTerminal().writer()` is available on `CommandContext` for programmatic targets; use the command registration style and imports appropriate to that version. The helper only prints a newline and flushes upon finishing, while the final message is returned by the command for the result handler to display once.

### Do Not Update Too Frequently

Avoid writing a line on every loop iteration if work runs thousands of times per second. Practical rules:

- For tasks with a known total number of steps, update every 1–5% or after a fixed number of records.
- For long-running tasks where total steps are unknown, update status on a time interval, such as every half second.
- Always emit the completion milestone, even if the previous update had not reached the threshold.
- Call `flush()` after writing a status that must appear immediately; no need to flush for every granular log.
- After using `\r`, write `\n` before printing the next message.

If output is redirected to a file or CI log, `\r` may be stored literally as a control character rather than overwriting the previous line. In non-interactive mode, use line-by-line output and reduce update frequency.

## When Total Steps Are Unknown

Without a total step count, a reliable percentage cannot be computed. Use status messages like:

```text
Connecting to server...
Downloading data...
Verifying signature...
Writing data...
Synchronization complete.
```

In an interactive terminal, you can update a single line with short statuses:

```java
writer.print("\rWaiting for response from server...");
writer.flush();

// After the task finishes
writer.println("\rResponse received.");
writer.flush();
```

Do not fabricate a percentage from elapsed time if the application has no basis for estimation. For tasks of indeterminate duration, a spinner communicates "working" more accurately than a fake incrementing progress bar.

## `ProgressView` in Spring Shell Terminal UI

`ProgressView` is a built-in view for displaying progress information. The view tracks state including:

- `tickStart`: starting value of the progress scale.
- `tickEnd`: ending value.
- `tickValue`: current value.
- `running`: running state.
- `startTime` and `updateTime`: start timestamp and most recent update timestamp.

By default, `ProgressView` has three visual parts: description text, spinner, and percentage. You can create a scale from `0` to `100` or pass custom bounds via the `ProgressView(int tickStart, int tickEnd)` constructor. Commonly used methods:

| Method | Effect |
| --- | --- |
| `setDescription(String)` | Set the task description |
| `setSpinner(Spinner)` | Choose a specific spinner |
| `start()` | Start the progress view's runtime logic |
| `setTickValue(int)` | Set the current value within the declared bounds |
| `tickAdvance(int)` | Increment or decrement the current tick |
| `getState()` | Read the progress state |
| `stop()` | Stop the runtime logic |

If `setTickValue()` receives a value below or above the bounds, the view clamps it between `tickStart` and `tickEnd`. `tickAdvance()` also accepts negative numbers to step backward, though normal tasks should only advance when a step genuinely completes.

### Placing the Progress View in the Command Display Area

`ProgressView` is a `View`, so it must be attached to Terminal UI's rendering mechanism. For commands running inside the REPL, `ViewComponentBuilder` creates a `ViewComponent` that does not take over the full screen. The component can run asynchronously while the command performs work.

The example below uses the Spring Shell 4.x API:

```java
import java.util.List;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.jline.tui.component.ViewComponent;
import org.springframework.shell.jline.tui.component.ViewComponentBuilder;
import org.springframework.shell.jline.tui.component.view.control.ProgressView;
import org.springframework.stereotype.Component;

@Component
public class ImportCommands {

    private final ViewComponentBuilder viewComponentBuilder;
    private final ImportService importService;

    public ImportCommands(
            ViewComponentBuilder viewComponentBuilder,
            ImportService importService) {
        this.viewComponentBuilder = viewComponentBuilder;
        this.importService = importService;
    }

    @Command(name = "data import", description = "Import data with a progress bar")
    public String importData() {
        List<ImportRecord> records = importService.loadPendingRecords();
        if (records.isEmpty()) {
            return "No data to import.";
        }

        ProgressView progress = new ProgressView(0, records.size());
        progress.setDescription("Importing data");

        ViewComponent component = viewComponentBuilder.build(progress);
        ViewComponent.ViewComponentRun viewRun = component.runAsync();

        int completed = 0;
        try {
            progress.start();
            for (ImportRecord record : records) {
                importService.importOne(record);
                progress.setTickValue(++completed);
            }
        }
        finally {
            progress.stop();
            component.exit();
            viewRun.await();
        }

        return "Imported " + completed + " records.";
    }
}
```

`ViewComponent` manages the display loop while the command continues executing. `runAsync()` starts the view loop; the command updates `tickValue` after each completed record. The `finally` block stops progress and instructs the view to exit even if the service throws an exception. This example focuses on the progress view lifecycle; `ImportRecord`, `ImportService`, and command registration belong to the application.

For cancellable or long-running tasks, also manage worker state and cancel background work when the component is closed. Never leave a view running after the command has finished.

### Package Differences Between 3.4.x and 4.x

Terminal UI retains similar concepts, while packages changed between the two major versions:

| Component | Spring Shell 3.4.x | Spring Shell 4.x |
| --- | --- | --- |
| `ProgressView` | `org.springframework.shell.component.view.control.ProgressView` | `org.springframework.shell.jline.tui.component.view.control.ProgressView` |
| `ViewComponent` | `org.springframework.shell.component.ViewComponent` | `org.springframework.shell.jline.tui.component.ViewComponent` |
| `ViewComponentBuilder` | `org.springframework.shell.component.ViewComponentBuilder` | `org.springframework.shell.jline.tui.component.ViewComponentBuilder` |
| `TerminalUI` | `org.springframework.shell.component.view.TerminalUI` | `org.springframework.shell.jline.tui.component.view.TerminalUI` |
| `EventLoop` | `org.springframework.shell.component.view.event.EventLoop` | `org.springframework.shell.jline.tui.component.view.event.EventLoop` |

When migrating code from 3.4.x to 4.x, update imports per this table and re-verify resolved dependencies/APIs. It is not only `ProgressView` that moved packages; `ViewComponent`, builders, the event loop, and other views also belong to the new package tree.

## `ProgressView` Events

Progress view emits three lifecycle events:

| Event | Timing |
| --- | --- |
| `ProgressViewStartEvent` | Progress tracking starts |
| `ProgressViewStateChangeEvent` | Progress state changes |
| `ProgressViewEndEvent` | Progress tracking stops |

These events are useful when the application needs to record timing, update a status bar, or measure progress. For example, in Spring Shell 4.x, you can observe state changes via `ViewComponent`'s event loop:

```java
component.getEventLoop()
        .viewEvents(ProgressView.ProgressViewStateChangeEvent.class, progress)
        .subscribe(event -> {
            ProgressView.ProgressState state = event.args().state();
            metrics.recordProgress(state.tickValue(), state.tickEnd());
        });
```

`EventLoop` coordinates events and view update cadence. Use events to observe state or update auxiliary data; do not write extra terminal lines on every event because doing so disrupts the progress display. If you register a subscriber that outlives the component, cancel the subscription when the component exits.

## Controlled Screen Updates

Terminal UI manages the display area via `View`, `Screen`, and `EventLoop`. `TerminalUI` provides `redraw()` to request a full-screen redraw; this request is queued onto the event loop and processed as soon as possible. There is no need to manually clear the terminal and redraw the entire screen inside every business loop.

Some principles:

- Let `ProgressView` manage the spinner, percentage, and description within its own view area.
- Only update `tickValue` when actual progress occurs.
- Do not call `TerminalUI.redraw()` repeatedly in a loop; the event loop is responsible for coordinating redraws.
- Do not mix `System.out`, raw ANSI codes, and TUI rendering in the same screen region.
- Use `StatusBarView` for brief status that persists across the screen; use `ProgressView` for tasks with a start and end.
- Clean up views, spinners, subscriptions, and workers in `finally` or the corresponding lifecycle hook.

Spring Shell's Terminal UI is marked in the 4.0.4 documentation as an experimental feature and may have breaking changes. If your application requires a complex TUI, pin versions, test on target terminals, and review the migration guide before upgrading.

## Handling Progress When a Command Runs Non-Interactively

TUI and spinners are designed for interactive terminals. When a command runs from a script file, CI, or with redirected output, choose stable text output:

```text
Import started: 1200 records
Import progress: 25% (300/1200)
Import progress: 50% (600/1200)
Import progress: 75% (900/1200)
Import progress: 100% (1200/1200)
Import completed: 1200 records
```

In automated environments:

- Do not rely on colors, spinners, cursor movement, or full-screen redraws.
- Log milestones sparsely enough that logs do not bloat.
- Use stable messages so monitoring systems can search them if needed.
- Return the proper exit code when a task fails; an "in progress" message does not mean the command succeeded.
- Never put secrets or sensitive data in progress descriptions.

If output must be parsed by another machine, consider a structured format such as JSON Lines instead of strings containing `\r` characters or spinners.

## Common Mistakes

| Mistake | Consequence | How to Fix |
| --- | --- | --- |
| Printing a line for every record | Terminal/logs are spammed | Update by percentage or time interval |
| Using `\r` in CI logs | Carriage return characters appear verbatim or make logs hard to read | Use `println` at milestones or print only the final result |
| Showing a percentage when total is unknown | Users receive misleading information | Use a spinner or status description |
| Failing to call `flush()` on single-line updates | Progress may stay stuck in the buffer | Flush after each update that must appear immediately |
| Forgetting a newline after the progress line | Final result appends onto the progress line | Print a newline before the completion message |
| Creating `ProgressView` without attaching to a view component | No display area to render | Use `ViewComponentBuilder` or `TerminalUI` |
| Forgetting `start()`/`stop()` | Spinner/runtime logic does not follow lifecycle | Start before doing work and stop in `finally` |
| Forgetting `component.exit()` | Render loop may keep running after the command | Request component exit during cleanup |
| Calling redraw continuously | Terminal flickers or wastes resources | Let the event loop coordinate updates |
| Using 3.x imports in 4.x | Fails to compile | Update packages according to major version |
| TUI stays running after a business error | UI hangs or holds the terminal | Stop the view and worker in `finally` |

## Testing Progress Reporting

Tests should verify both content and display lifecycle:

| Case | What to Verify |
| --- | --- |
| Zero total steps | Command returns a "no data" message without creating a `0..0` scale |
| Successful task | Progress reaches the final value and the completion message appears once |
| Task fails partway through | View is stopped and component exits; exception is still handled per command contract |
| Task with thousands of steps | Number of progress line writes is throttled |
| Task with unknown total | No fake percentage is displayed |
| Interactive terminal | `\r`, flush, or TUI renders properly |
| Redirected output | No spinners or control characters cluttering logs |
| View events | Start/state change/end are emitted in proper lifecycle order |
| Terminal resize | View stays within valid display bounds |
| Cancel/interrupt | Worker stops and UI is cleaned up |
| Spring Shell upgrade | Packages and TUI behavior are re-tested on the new version |

For line reporters, you can test with `StringWriter`/`PrintWriter` to verify update thresholds and the final message. For TUI, use Spring Shell's terminal test harness to verify views and events in a simulated terminal environment; a unit test calling `setTickValue()` alone does not prove the screen actually renders.

## Workflow for Implementing a Progress Indicator

1. Determine whether total steps are known in advance and choose percentage or spinner.
2. Choose line-based output for simple commands/scripts, or `ProgressView` for interactive terminals.
3. If updating a single line, use `PrintWriter`, `\r`, `flush()`, and throttle frequency.
4. If using TUI, configure `ProgressView`, attach it to `ViewComponent`/`TerminalUI`, and manage the `start()`/`stop()` lifecycle.
5. Advance ticks only after a unit of work completes.
6. Use `finally` to stop the view, request component exit, and cancel subscriptions.
7. Test interactive terminals, non-interactive mode, redirected output, errors, and task cancellation.

Good progress reporting helps users see that a command is still working and how far along it is. Updating at meaningful milestones, letting the event loop manage redraws, and cleaning up views promptly keeps the terminal readable, avoids log spam, and helps commands run reliably in both interactive and automated environments.

## References

- [ProgressView – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/tui/views/progress.html)
- [Terminal UI – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/tui/index.html)
- [TerminalUI API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/view/TerminalUI.html)
- [ViewComponent API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/ViewComponent.html)
- [ViewComponentBuilder API – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/ViewComponentBuilder.html)
- [ViewComponentExecutor API – Spring Shell 4.0.4](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/ViewComponentExecutor.html)
- [EventLoop API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/view/event/EventLoop.html)
- [ProgressView API – Spring Shell 4.0.3](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/view/control/ProgressView.html)
- [ProgressView – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/tui/views/progress.html)
- [ProgressView API – Spring Shell 3.4.3](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/control/ProgressView.html)
- [ViewComponent API – Spring Shell 3.4.x](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/ViewComponent.html)
