# Handling Long-Running Tasks, Progress, and Cancellation Requests

A Spring Shell command may need to export thousands of records, synchronize data, create backups, or invoke a remote service. Running all that work directly on the command processing thread can leave the terminal unresponsive for a long time. Users cannot tell whether the task is still running or hung, and they have no way to request a safe stop.

When integrating with Spring, separate task execution from CLI presentation. **TaskExecutor** runs work on worker threads; services report progress at business milestones; **ProgressView** renders progress in the terminal; and a cancellation signal is forwarded to the worker so it stops proactively. Spring Shell 3.4 also provides **ViewComponent** to run views asynchronously in a non-fullscreen terminal.

The crucial point is that these three lifecycles are independent:

1. The business task performs the export, backup, or data synchronization.
2. The view displays the spinner, percentage, messages, and cancel button.
3. The command coordinates, awaits the result, and returns the final message.

Closing the view does not mean the business task has stopped. Similarly, **Future.cancel(true)** only sends an interrupt request; the worker must cooperate by checking that request and releasing resources.

## 1. Integration model

A clean architecture can be organized as follows:

```mermaid
flowchart TD
    A["Spring Shell command"] --> B["TaskControl"]
    A --> C["ViewComponent"]
    C --> D["ProgressView"]
    C --> E["ButtonView: Cancel"]
    E --> B
    A --> F["AsyncTaskExecutor"]
    F --> G["Business service"]
    G --> H["ProgressUpdate"]
    H --> I["EventLoop.dispatch"]
    I --> D
    G --> J["TaskOutcome"]
    J --> A
```

| Component | Responsibility |
| --- | --- |
| Command | Accept parameters, create task and view, await outcome, return final message |
| AsyncTaskExecutor | Execute task on a Spring-managed thread pool |
| Business service | Perform business logic and report progress milestones |
| TaskControl | Hold cancellation request flag and check interrupt state |
| ProgressView | Display description, spinner, and percentage |
| EventLoop | Transfer progress updates from worker to UI thread |
| ViewComponent | Run the view separately so the command can still await the task |

Do not let business services depend directly on ProgressView. The service only needs a callback or progress-reporting interface. That way, the same service can be called from interactive commands, non-interactive commands, tests, or background jobs.

## 2. Configuring a Spring-managed executor

Spring Framework provides TaskExecutor to dispatch Runnables to an executor. ThreadPoolTaskExecutor is a common choice when you need to bound worker count and queued tasks.

Example configuring a dedicated executor for tasks launched by Spring Shell:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;

@Configuration
public class ShellTaskConfiguration {

    @Bean
    ThreadPoolTaskExecutor shellTaskExecutor() {
        ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
        executor.setCorePoolSize(2);
        executor.setMaxPoolSize(4);
        executor.setQueueCapacity(20);
        executor.setThreadNamePrefix("shell-task-");
        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(10);
        return executor;
    }
}
```

Spring manages the bean lifecycle and initializes ThreadPoolTaskExecutor; there is no need to call initialize() manually inside the @Bean method. The values above are illustrative. Choose thread counts and queue capacity based on workload type, machine resources, and downstream service limits.

Key properties to understand:

- corePoolSize is the number of background threads retained in the pool.
- maxPoolSize is the maximum thread limit once the queue is full.
- queueCapacity bounds how many pending tasks can be queued.
- threadNamePrefix helps identify workers in logs or thread dumps.
- waitForTasksToCompleteOnShutdown and awaitTerminationSeconds control how the executor awaits tasks when the application context closes.

Avoid keeping an unbounded queue for tasks that can be submitted repeatedly. When the queue is full or the pool cannot accept more work, the executor can reject tasks with TaskRejectedException. Commands must catch this case and inform the user that the system is busy.

You can inject AsyncTaskExecutor to call submit(...) and obtain a Future:

```java
import org.springframework.core.task.AsyncTaskExecutor;
import org.springframework.beans.factory.annotation.Qualifier;

public class ExportServiceRunner {

    private final AsyncTaskExecutor taskExecutor;

    public ExportServiceRunner(
            @Qualifier("shellTaskExecutor") AsyncTaskExecutor taskExecutor) {
        this.taskExecutor = taskExecutor;
    }
}
```

Basic TaskExecutor provides execute(Runnable). AsyncTaskExecutor adds submit methods returning a Future, which is appropriate when a command needs a handle to monitor or cancel the task.

## 3. Decoupling progress from the UI

Services should report progress using plain data. For instance, a progress record can carry processed count, total count, and a current description:

```java
public record TaskProgressUpdate(
        int percent,
        long completed,
        long total,
        String description) {
}
```

A small callback lets the service emit progress without knowing who renders it:

```java
import java.util.function.Consumer;

public interface ProgressReporter extends Consumer<TaskProgressUpdate> {
}
```

The service accepts TaskControl and ProgressReporter:

```java
public void export(
        ExportRequest request,
        TaskControl control,
        ProgressReporter reporter) throws Exception {

    List<ExportRecord> records = repository.findRecords(request);
    int total = records.size();
    int completed = 0;

    if (total == 0) {
        reporter.accept(new TaskProgressUpdate(
                100, 0, 0, "No records to export"
        ));
        return;
    }

    for (ExportRecord record : records) {
        control.checkCancellation();
        writer.write(record);
        completed++;

        if (completed % 10 == 0 || completed == total) {
            int percent = total == 0 ? 100 : completed * 100 / total;
            reporter.accept(new TaskProgressUpdate(
                    percent,
                    completed,
                    total,
                    "Exported " + completed + "/" + total + " records"
            ));
        }
    }
}
```

ExportRequest, ExportRecord, repository, and writer represent your application's domain models and business services. The example reports progress every ten records to avoid flooding updates. For very fast operations, reporting at start, a few intermediate milestones, and completion may suffice.

### Computing percentage accurately

Display a percentage only when total work is known:

\[
\text{percent} =
\left\lfloor
\frac{\text{completed}}{\text{total}} \times 100
\right\rfloor
\]

If the total item count is unknown, do not fabricate an estimated percentage. Display a spinner along with a description or counter such as Processed 1,240 items. When total equals 0, handle that case explicitly to avoid division by zero.

Progress should reflect actually completed work. Do not advance the percentage before the write operation or service call succeeds. For multi-stage tasks with uneven costs, consider displaying the stage name and per-stage progress instead of summing step counts misleadingly.

## 4. Creating a cooperative cancellation signal

Java cannot safely force arbitrary code to stop instantaneously. The standard pattern is sending a cancellation request and having the worker check for it at safe stopping points.

```java
import java.util.concurrent.Future;
import java.util.concurrent.atomic.AtomicBoolean;

public final class TaskControl {

    private final AtomicBoolean cancelRequested = new AtomicBoolean();
    private final AtomicBoolean started = new AtomicBoolean();
    private volatile Future<?> future;

    public void attach(Future<?> future) {
        this.future = future;
        if (started.get() && cancelRequested.get()) {
            future.cancel(true);
        }
    }

    public void begin() throws InterruptedException {
        started.set(true);
        checkCancellation();
    }

    public void requestCancel() {
        cancelRequested.set(true);
        Future<?> current = future;
        if (started.get() && current != null) {
            current.cancel(true);
        }
    }

    public boolean isCancellationRequested() {
        return cancelRequested.get();
    }

    public void checkCancellation() throws InterruptedException {
        if (cancelRequested.get() || Thread.currentThread().isInterrupted()) {
            throw new InterruptedException("Task cancellation requested");
        }
    }
}
```

requestCancel() sets the flag first, then interrupts if the worker has started. begin() and checkCancellation() also cover cases where cancellation was requested before the worker was dequeued. attach() covers cases where the worker started before the Future was attached to the control object.

The worker must call checkCancellation() at reasonable stopping points:

```java
for (ExportRecord record : records) {
    control.checkCancellation();
    writer.write(record);
    control.checkCancellation();
    reportProgress(record);
}
```

For tasks with large coarse-grained steps, check between steps. For long-running loops, check more frequently. Avoid checking on every tiny operation if doing so measurably degrades performance.

### Cancelling a task is different from cancelling the UI

Future.cancel(true) requests that the executing thread be interrupted. The worker must check interrupt status or throw InterruptedException when interrupted. If an I/O library or HTTP client does not respond to thread interruption, configure timeouts or call that library's own request cancellation API.

Never swallow InterruptedException and continue looping. If you catch it to update state, restore the interrupt flag via Thread.currentThread().interrupt() when appropriate and exit the task.

Future.cancel(true) also does not automatically roll back changes already committed to a database or remote system. If operations have side effects, design idempotency, transactions, or compensating business steps.

## 5. Managing task states

Do not model only two states (running and done). When a user clicks cancel, there is a window between receiving the request and the worker actually stopping:

| State | Meaning |
| --- | --- |
| PENDING | Task has been accepted but has not started |
| RUNNING | Worker is actively executing |
| CANCEL_REQUESTED | Cancellation requested; worker is stopping at a safe point |
| CANCELLED | Worker has exited and completed post-cancellation cleanup |
| SUCCEEDED | Work finished successfully |
| FAILED | Work terminated due to an error |

CANCEL_REQUESTED is not CANCELLED. If the worker is awaiting a remote request or writing a large file, it may take time to react. Report CANCELLED only after the worker has stopped and finished required cleanup.

Keep a separate completion handle to know when the worker has truly finished. A Future transitions to cancelled as soon as the interrupt is sent, while the worker's finally block may still be running. If you need to wait for cleanup to complete, use a CompletableFuture<TaskOutcome> or dedicated completion handle updated by the worker in finally.

## 6. Updating ProgressView in Spring Shell 3.4

ProgressView is a built-in view for displaying progress. By default it includes text, spinner, and percentage items. It takes a tick range; for example, new ProgressView(0, 100) uses a 0-to-100 scale.

Commonly used methods:

| Method | Effect |
| --- | --- |
| setDescription(String) | Set the progress description |
| setTickValue(int) | Set progress value; clamped within tick bounds |
| tickAdvance(int) | Increment or decrement the current tick |
| start() | Start runtime logic, such as the spinner |
| stop() | Stop runtime logic |
| getState() | Read a snapshot of progress state |

Example:

```java
import org.springframework.shell.component.view.control.ProgressView;

ProgressView progress = new ProgressView(0, 100);
progress.setDescription("Preparing data");
progress.start();

progress.setTickValue(25);
progress.setDescription("Processed 25%");

progress.setTickValue(70);
progress.setDescription("Processed 70%");

progress.setTickValue(100);
progress.setDescription("Complete");
progress.stop();
```

ProgressView has no default key bindings. Therefore, if you want users to be able to request cancellation, add an explicit button or shortcut. Do not assume pressing Esc will automatically cancel the job.

ProgressView emits ProgressViewStartEvent, ProgressViewStateChangeEvent, and ProgressViewEndEvent. You can observe them for telemetry or to synchronize other UI components. View progress events describe UI rendering lifecycle; they do not replace the worker's business status.

## 7. Forwarding updates from worker to EventLoop

Workers run on a thread pool, while views are managed by an event loop. Do not let workers write directly to the terminal or mutate views arbitrarily. Dispatch a message into the event loop and update the view inside a subscriber.

Spring Shell 3.x's EventLoop accepts Spring Messages. You can use EventLoop.Type.USER for application payloads:

```java
import org.springframework.messaging.support.MessageBuilder;
import org.springframework.shell.component.message.ShellMessageHeaderAccessor;
import org.springframework.shell.component.view.event.EventLoop;

void dispatchProgress(EventLoop eventLoop, TaskProgressUpdate update) {
    eventLoop.dispatch(
            MessageBuilder.withPayload(update)
                    .setHeader(
                            ShellMessageHeaderAccessor.EVENT_TYPE,
                            EventLoop.Type.USER
                    )
                    .build()
    );
}
```

On the view side, subscribe to the corresponding message type:

```java
import org.springframework.shell.component.view.event.EventLoop;

eventLoop.events(EventLoop.Type.USER, TaskProgressUpdate.class)
        .subscribe(update -> {
            progress.setDescription(update.description());
            if (update.total() > 0) {
                progress.setTickValue(update.percent());
            }
        });
```

The subscriber receives updates on the event loop and mutates the view in step with the UI lifecycle. This decouples workers from the terminal while avoiding concurrent terminal writes or redraw races.

Do not dispatch a message for every byte or every record if a job processes millions of items. Emit updates only when percentage changes, at reasonable time intervals, or at stage boundaries. You can coalesce multiple changes into the latest snapshot to avoid flooding the event loop.

## 8. Running views asynchronously with ViewComponent

In Spring Shell 3.4, ViewComponent runs a view in a mode that does not take over the entire terminal. ViewComponentBuilder builds a view component from a root view. runAsync() runs the view loop asynchronously and returns a ViewComponentRun, letting you wait on, check completion of, or cancel the view loop.

A command extending AbstractShellComponent can obtain the builder via getViewComponentBuilder():

```java
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;

@ShellComponent
public class ExportCommands extends AbstractShellComponent {
    // Spring Shell provides getViewComponentBuilder() for components extending this base class.
}
```

Create a layout containing progress and a cancel button:

```java
import org.springframework.shell.component.ViewComponent;
import org.springframework.shell.component.view.control.ButtonView;
import org.springframework.shell.component.view.control.GridView;
import org.springframework.shell.component.view.control.ProgressView;

ProgressView progress = new ProgressView(0, 100);
progress.setDescription("Exporting data...");

ButtonView cancelButton = new ButtonView(
        "Request cancel",
        taskControl::requestCancel
);

GridView root = new GridView();
root.addItem(progress, 0, 0, 1, 2, 0, 0);
root.addItem(cancelButton, 1, 0, 1, 2, 0, 0);

ViewComponent component = getViewComponentBuilder().build(root);
ViewComponent.ViewComponentRun viewRun = component.runAsync();
progress.start();
```

ViewComponentBuilder configures the terminal UI and event loop for the view. ViewComponent.runAsync() runs the view on a separate thread so the command can continue coordinating work. ButtonView invokes taskControl.requestCancel(); the worker itself checks the cancellation request and stops business execution.

After the worker finishes, close the view:

```java
progress.stop();
component.exit();
viewRun.await();
```

component.exit() asks the view loop to terminate. viewRun.await() waits for that loop to complete. viewRun.cancel() also cancels the component view run, but it only controls the UI lifecycle; call taskControl.requestCancel() to signal cancellation to the business task.

## 9. Wiring command, worker, and view together

The coordination sequence inside a command can look like this:

1. Create TaskControl, CompletableFuture<TaskOutcome>, and ProgressView.
2. Build ViewComponent, subscribe to TaskProgressUpdate, and start the view asynchronously.
3. Submit the worker to AsyncTaskExecutor and attach the Future to TaskControl.
4. Worker calls the service, checks for cancellation, and dispatches updates through EventLoop.
5. Cancel button sets the cancellation flag and sends an interrupt if the worker has started.
6. Command awaits TaskOutcome, then closes the progress view and returns the result.

Example worker submission:

```java
CompletableFuture<TaskOutcome> completion = new CompletableFuture<>();

Future<?> future = taskExecutor.submit(() -> {
    try {
        taskControl.begin();
        exportService.export(
                request,
                taskControl,
                update -> dispatchProgress(eventLoop, update)
        );
        completion.complete(TaskOutcome.succeeded());
    }
    catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
        completion.complete(TaskOutcome.cancelled());
    }
    catch (Exception ex) {
        completion.complete(TaskOutcome.failed(ex));
    }
});

taskControl.attach(future);
```

TaskOutcome is an application-defined result type holding SUCCEEDED, CANCELLED, or FAILED plus any exception. The completion future is completed by the worker after handling the outcome; it notifies the command that the worker has exited execution.

The command can wait for completion while still honoring interrupts on the calling thread:

```java
private TaskOutcome awaitOutcome(
        CompletableFuture<TaskOutcome> completion,
        TaskControl taskControl) {

    boolean interrupted = false;
    try {
        while (true) {
            try {
                return completion.get();
            }
            catch (InterruptedException ex) {
                interrupted = true;
                taskControl.requestCancel();
            }
            catch (ExecutionException ex) {
                return TaskOutcome.failed(ex.getCause());
            }
        }
    }
    finally {
        if (interrupted) {
            Thread.currentThread().interrupt();
        }
    }
}
```

This wait loop sends a cancellation request when the command thread is interrupted, yet still waits for the worker to finish cleanup before returning. In real applications, catch TaskRejectedException when submission fails and close the view in a finally block even if the worker failed to start.

When TaskOutcome is CANCELLED, return a clear message stating the task was stopped. When FAILED, display a sanitized error and keep technical details in logs. Never return a success message merely because the command closed the progress view.

## 10. Choosing between ProgressView, spinner, and percentage

Not every task can compute a meaningful percentage:

| Workload characteristic | How to display |
| --- | --- |
| Known item count or step count | Progress bar and percentage |
| Unknown duration or total work | Spinner and stage description |
| Items countable but total unknown | Processed counter, no fake percentage |
| Multiple distinct stages | Stage name and per-stage progress |
| Parallel subtasks | Aggregated progress from completed subtasks |

If the total item count changes during execution, decide explicitly whether percentage is based on the initial total or updated total. If a stable number cannot be produced, a spinner plus descriptive status is more honest.

If you want to omit the percentage item altogether when the total is unknown, create a ProgressView with only text and spinner:

```java
import org.springframework.shell.geom.HorizontalAlign;
import org.springframework.shell.component.view.control.ProgressView;

ProgressView progress = new ProgressView(
        ProgressView.ProgressViewItem.ofText(10, HorizontalAlign.LEFT),
        ProgressView.ProgressViewItem.ofSpinner(3, HorizontalAlign.LEFT)
);
progress.setDescription("Synchronizing data...");
progress.start();
```

For multi-stage jobs, progress can be weighted:

\[
\text{overall} = \sum_{i=1}^{n} w_i \times p_i
\]

Where w_i is the stage weight summing to 1, and p_i is that stage's completion ratio from 0 to 1. Use this only when you have reasonable cost estimates per stage; otherwise, display the current stage and counter rather than fabricating unreliable percentages.

## 11. Distinguishing cancellation, timeout, and failure

These three outcomes require separate messages and handling:

| Outcome | Cause | Suggested message |
| --- | --- | --- |
| Cancelled | User requested stop and worker stopped | Task was cancelled. |
| Timeout | Exceeded application-configured time limit | Task exceeded the allowed time limit. |
| Failure | Service or downstream system threw an exception | Task failed. Reference ID: ... |

A timeout may trigger the same cancellation mechanism, yet the underlying reason must be preserved separately so users know why the task stopped. When a task is cancelled by the user, do not log it as an unexpected system failure.

Do not turn every InterruptedException into a generic error. Inside a worker context, this exception usually signals a stop request. Conversely, do not treat every exception as cancellation; I/O or authentication errors are still failures.

## 12. Tasks that must continue after the command exits

ThreadPoolTaskExecutor runs inside the current Spring Boot process. When the application shuts down, the executor goes through shutdown; awaiting tasks in memory does not turn an in-memory worker into a durable job.

If users need to:

- Leave the shell while the task keeps running.
- Close the terminal and reconnect later to check progress.
- Restart the application and resume from a checkpoint.
- Monitor a job across multiple CLI sessions.

then a durable job model is required. Persist jobId, status, progress, start time, checkpoints, and errors in a database; or use Spring Batch, a queue, or a separate worker service. One command submits the request and returns a jobId; other commands query status or request cancellation by job.

Do not rely on an AtomicBoolean, Future, or singleton bean if state must survive restarts. Those objects exist only in the current process's memory.

## 13. Running in interactive vs. non-interactive mode

ProgressView and cancel buttons require a terminal capable of interactive input. For commands running in scripts or CI/CD, provide a keyboard-free path:

| Mode | Progress | Cancellation |
| --- | --- | --- |
| Interactive | ProgressView, spinner, percentage, and messages | Cancel button or keybinding sends cancellation token |
| Non-interactive | Milestone logs or JSON output | Process interrupt, timeout, or job management API |
| Out-of-process job | Durable persisted job status | Cancel command/API by jobId |

If a command makes sense only with an interactive terminal, restrict it to interactive mode using Spring Shell 3.x APIs. For automation, provide flags and structured output instead of waiting for button clicks.

In non-interactive mode, avoid streaming spinner frames to stdout because they corrupt output scripts need to parse. Write progress updates to stderr/logs or return a JSON snapshot with stable fields such as jobId, status, completed, total, and message.

## 14. Testing long-running tasks and cancellation

Do not only test that the progress bar changed. Verify that the worker actually stops, ends in the right final state, and releases resources.

**Testing progress:**

- Task with zero total items.
- Task with a single item.
- Task with many items updating at milestones.
- Unknown total item count.
- Progress stays within tick bounds.
- Progress description reflects the active stage accurately.

**Testing cancellation:**

- Cancel before the worker starts.
- Cancel while the worker is running between steps.
- Cancel while the worker is blocked on interruptible or timed-out I/O.
- Worker stops at checkpoint and executes cleanup.
- Final outcome is CANCELLED, not SUCCEEDED.
- Cancelling after task completion does not alter the succeeded outcome.

**Testing Spring Shell integration:**

- Cancel button triggers TaskControl.requestCancel().
- Worker updates flow through the event loop and are received by the view.
- Closing ViewComponent is not mistaken for business task cancellation.
- Command closes subscriptions, progress runtime, and view in finally.
- TaskRejectedException is presented as a clear message.
- Non-interactive commands do not wait for input or render spinners.

Use CountDownLatch, CompletableFuture, or a controllable fake service to test race conditions deterministically. Avoid long Thread.sleep() calls to guess when a worker is running.

## 15. Common mistakes

| Symptom | Cause | Solution |
| --- | --- | --- |
| Terminal freezes | Work runs synchronously on the command thread or event loop | Run worker via AsyncTaskExecutor |
| Progress stays at 0% | Service emits no updates or updates never reach event loop | Check callback and message dispatch |
| Percentage jumps to 100% early | Advancing progress before business step completes | Report only after step succeeds |
| Cancel button closes view yet worker keeps running | Only cancelled ViewComponentRun | Call TaskControl.requestCancel() for the worker |
| Future.cancel(true) does not stop work | Worker or called library ignores interrupts | Check cancellation token, timeouts, and client cancel APIs |
| Task reports cancelled yet keeps writing data | Missing cancellation checks between steps or committed side effects | Add checkpoints and design transactions/idempotency |
| Command reports cancelled immediately while worker cleans up | Using Future state as business completion status | Await separate completion handle updated by worker |
| Task queue grows continuously | Unbounded queue or lack of backpressure | Set queue capacity and handle task rejection |
| UI overwhelmed by updates | Worker dispatches too many messages | Coalesce or throttle update frequency |
| Spinner keeps spinning after finish | Forgot to call ProgressView.stop() | Stop progress in finally |
| Task lost when shell closes | State kept only in memory | Use a durable job store or external worker |

## 16. Implementation checklist

- Place long-running business logic in services, never inside UI rendering callbacks.
- Use ThreadPoolTaskExecutor with bounded pool size and queue capacity.
- Retain a Future or task handle to track work.
- Report progress as plain data without depending on ProgressView.
- Show percentages only when total work is known.
- Forward updates from workers via EventLoop.
- Use ProgressView to render spinner, description, and tick values.
- Provide an explicit button or shortcut to request cancellation.
- Check the cancellation token at safe stopping points.
- Handle interruption and cleanup properly.
- Distinguish CANCEL_REQUESTED from CANCELLED.
- Do not confuse cancelling ViewComponentRun with cancelling the business task.
- Handle task rejections, timeouts, and exceptions separately.
- Close subscriptions, progress runtime, and view in finally.
- Use a durable job store or external worker if tasks must outlive the shell process.
- Test interactive mode, non-interactive mode, and cancellation race conditions.

## References

- [Spring Shell 3.4.3 — ProgressView](https://docs.spring.io/spring-shell/reference/3.4/tui/views/progress.html)
- [Spring Shell 3.4.3 — ViewComponent API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/ViewComponent.html)
- [Spring Shell 3.4.3 — ViewComponentBuilder API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/ViewComponentBuilder.html)
- [Spring Shell 3.4.3 — ViewComponentExecutor API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/ViewComponentExecutor.html)
- [Spring Shell 3.4.3 — ViewComponentRun API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/ViewComponent.ViewComponentRun.html)
- [Spring Shell 3.4.3 — EventLoop API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/view/event/EventLoop.html)
- [Spring Shell 3.4.3 — ShellMessageHeaderAccessor API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/component/message/ShellMessageHeaderAccessor.html)
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Framework 6.1 — AsyncTaskExecutor API](https://docs.spring.io/spring-framework/docs/6.1.11/javadoc-api/org/springframework/core/task/AsyncTaskExecutor.html)
- [Spring Framework 6.1 — ThreadPoolTaskExecutor API](https://docs.spring.io/spring-framework/docs/6.1.14/javadoc-api/org/springframework/scheduling/concurrent/ThreadPoolTaskExecutor.html)
