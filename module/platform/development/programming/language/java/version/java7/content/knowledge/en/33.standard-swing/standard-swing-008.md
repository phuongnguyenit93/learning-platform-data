# Keeping UI Operations on the Event Dispatch Thread in Java Swing

## 1. The Problem: Why Does a Swing UI Need a Dedicated Thread?

In Swing, when a user clicks a button, types a key, drags a window, or when the system requests a repaint, events are processed on the **Event Dispatch Thread (EDT)** — the UI's event dispatch thread. Most Swing components such as `JFrame`, `JButton`, `JLabel`, `JTextField`, `JTable`, and their associated models **are not designed for arbitrary concurrent access from multiple threads**.

Therefore, two rules must be upheld simultaneously:

1. **Create and update Swing UI state on the EDT** (except for operations explicitly documented in the API as thread-safe from other threads).
2. **Never place slow work on the EDT**: networking, database queries, large file processing, long computational loops, `Thread.sleep`, waiting on locks, or blocking for a background task to finish must be moved off the EDT.

If you violate the first rule, the program can suffer data races, inconsistent rendering, or hard-to-reproduce bugs. If you violate the second rule, the EDT becomes busy and cannot process subsequent events in time: the window stops responding, repaints lag, and buttons fail to respond as expected.

This knowledge **still applies on Java 17+ and modern Java releases**. This lesson uses officially supported Swing APIs: `SwingUtilities`, `EventQueue`, `SwingWorker`, `javax.swing.Timer`, and try-with-resources when background work opens resources. It does not use obsolete UI patterns or internal APIs.

## 2. Threading Execution Model

A typical Swing program has at least two groups of work:

- **EDT**: creates/configures components, receives `ActionEvent`, updates labels, models, progress bars, controls button states, repaints, and handles brief interactions.
- **Background threads**: fetch data over the network, read files, process images, run computations, or perform other tasks that may take time. Once results are ready, the background thread **posts UI updates back to the EDT**.

Diagram:

```text
main()
  |
  | SwingUtilities.invokeLater(...)
  v
EDT: create and display JFrame
  |
  | user clicks "Start"
  v
EDT: actionPerformed -> validate input, update buttons, call worker.execute()
  |                                             |
  | returns immediately                         v
  |                                   Worker: doInBackground()
  |                                   (I/O or computation)
  |                                             |
  |                      publish(...) / final result
  |                         |                   |
  v                         v                   v
EDT still handles clicks EDT: process(...)   EDT: done(...)
and paints UI            updates progress    gets result, re-enables button
```

Key point: `ActionListener.actionPerformed(...)` runs on the EDT for standard Swing button events, but it **must not perform long tasks itself**. Just because a callback runs on the right thread (the EDT) does not mean everything inside that callback belongs on that thread.

## 3. Initializing the UI Properly on the EDT

`main` is not automatically the EDT. To build and display a window consistently, schedule Swing initialization onto the EDT:

```java
import javax.swing.JFrame;
import javax.swing.SwingUtilities;

public final class StartSwing {
    public static void main(String[] args) {
        SwingUtilities.invokeLater(() -> {
            JFrame frame = new JFrame("Swing on EDT");
            frame.setDefaultCloseOperation(JFrame.DISPOSE_ON_CLOSE);
            frame.setSize(360, 180);
            frame.setLocationRelativeTo(null);
            frame.setVisible(true);
        });
    }
}
```

This example is standalone; save `StartSwing.java` and run:

```bash
javac -encoding UTF-8 StartSwing.java
java StartSwing
```

**Result:** a window titled “Swing on EDT” appears; the program prints nothing to stdout. The example requires a desktop environment with a windowing system; on a *headless* server, `JFrame` cannot create a GUI.

- `SwingUtilities.invokeLater(Runnable)` **enqueues work onto the event queue** and returns immediately to the caller thread. The task executes on the EDT after previously queued events have been processed. It guarantees no absolute timing and does not make slow work fast.
- If `invokeLater` is called while already on the EDT, the runnable is still queued to run **later**, not executed synchronously in place.
- `EventQueue.invokeLater(...)` in `java.awt` also posts tasks to the EDT's event queue; `SwingUtilities.invokeLater(...)` is the idiomatic call when working with Swing.

When a program has no active GUI or runs in a headless environment, do not unconditionally force `JFrame` creation.

## 4. Checking the Current Thread and Routing UI Updates

Use `SwingUtilities.isEventDispatchThread()` to check whether code is currently running on the EDT:

```java
// Snippet: statusLabel is a JLabel already initialized on the EDT.
if (SwingUtilities.isEventDispatchThread()) {
    statusLabel.setText("Ready");
} else {
    SwingUtilities.invokeLater(() -> statusLabel.setText("Ready"));
}
```

This is an **illustrative snippet**, not a standalone Java class. This pattern is useful at boundaries between background threads and the UI. However, a clean design usually already knows whether it is on the EDT: UI handlers update directly, while workers deliver events or results back to the EDT.

A guard to catch wrong-thread usage during development:

```java
private static void requireEdt() {
    if (!SwingUtilities.isEventDispatchThread()) {
        throw new IllegalStateException("Swing UI must be accessed on EDT");
    }
}
```

Use guards in functions that construct or mutate multiple components, especially when APIs can be called from multiple places. A guard catches bugs early; it does not automatically move work onto the EDT.

### How Do `invokeLater` and `invokeAndWait` Differ?

| API | Calling Thread | How It Works | When to Use |
| --- | --- | --- | --- |
| `SwingUtilities.invokeLater(task)` | EDT or another thread | Enqueues `task` and returns without waiting for completion | Asynchronous UI updates, building windows from `main` |
| `SwingUtilities.invokeAndWait(task)` | **Non-EDT threads only** | Waits until the EDT finishes running `task`; may throw `InterruptedException` or `InvocationTargetException` | Rare cases where caller genuinely must wait for a small EDT change |
| `SwingUtilities.isEventDispatchThread()` | Any thread | Returns boolean for the current calling thread | Checking threading invariants in debugging/tests |

Never call `invokeAndWait` **from the EDT**: waiting for the EDT itself to drain queued work is invalid and can hang if misused. Even when called from a background thread, `invokeAndWait` risks deadlock if the caller holds a lock that the EDT needs to acquire. In normal application flows, **prefer `invokeLater` or `SwingWorker`** over synchronous waiting.

A subtle mistake is placing heavy computation inside `invokeLater`:

```java
// Wrong for responsiveness: all slow work still runs on the EDT.
SwingUtilities.invokeLater(() -> {
    verySlowOperation();
    statusLabel.setText("Done");
});
```

`invokeLater` only **switches the execution thread**; it does not turn `verySlowOperation()` into a background task. Perform computation in a worker and update only `statusLabel` on the EDT.

## 5. Moving Slow Tasks to `SwingWorker`

`SwingWorker<T, V>` is the standard, still-supported choice when a background task is tied to a Swing UI:

- `T`: final return type of `doInBackground()`.
- `V`: intermediate data type sent via `publish(...)` for `process(List<V>)` to handle on the EDT.
- `doInBackground()` runs on a **worker thread**, suitable for slow tasks; do not access or mutate Swing components here.
- `process(...)` runs on the **EDT**, used for incrementally updating status, lists, or progress.
- `done()` runs on the **EDT** when the worker completes, fails, or is canceled; update final status and retrieve the result with `get()`.
- `execute()` starts the task once; **a `SwingWorker` instance can only be executed once**. To run again, create a new instance.

Do not call `worker.get()` from the EDT while the worker is still running: `get()` will **block the EDT**. Calling `get()` inside `done()` to obtain the result is a sound pattern because the worker has already finished when `done` runs; still handle `ExecutionException`, `InterruptedException`, and `CancellationException`.

`publish(...)`/`process(...)` can **coalesce multiple publish calls into one process call**: `process` receives a `List<V>`, so never assume a strict 1-to-1 callback per computation step. When displaying only the latest progress, use the last element in the list; when displaying every record, iterate the entire list in order.

In addition to `publish`, `SwingWorker.setProgress(int)` (values 0–100) fires a `"progress"` property change event; listeners are typically notified on the EDT. Progress events may also be coalesced. Do not rely on every individual percentage tick to trigger critical business logic.

### Snapshotting Input Before Running in the Background

An EDT handler should read required information from components **before** launching the worker:

```java
// Illustrative snippet inside an ActionListener (running on the EDT).
String keyword = searchField.getText();
searchButton.setEnabled(false);
// Then pass "keyword" (a String snapshot) to the background task.
```

The worker uses `keyword` instead of repeatedly calling `searchField.getText()` off the EDT. If the input data is a mutable list/model, create an immutable copy or appropriate synchronization contract before handing it to the worker. When the worker finishes, verify the result still belongs to the active request if the user has already changed selection, switched screens, or closed the window.

## 6. Standalone Java 17+ Example: Keeping the UI Responsive During Work

The following example demonstrates:

- **Start:** executes a 5-step task on `SwingWorker`, each step taking ~300 ms; `doInBackground` never touches Swing.
- **Test click:** increments a click counter on the EDT to verify the window stays responsive while the background task runs.
- **Cancel:** requests cancellation via `cancel(true)`; the worker cooperates by stopping when interrupted, and `done` restores button states.
- Progress bar: `publish(...)` sends percentage values; `process(...)` updates `JProgressBar` on the EDT.
- On completion: `done()` calls `get()`, displays the result or error, and allows starting another run.

Save as **`SwingEdtDemo.java`**:

```java
import java.awt.BorderLayout;
import java.awt.FlowLayout;
import java.awt.event.WindowAdapter;
import java.awt.event.WindowEvent;
import java.util.List;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import javax.swing.BorderFactory;
import javax.swing.JButton;
import javax.swing.JFrame;
import javax.swing.JLabel;
import javax.swing.JPanel;
import javax.swing.JProgressBar;
import javax.swing.SwingUtilities;
import javax.swing.SwingWorker;

public final class SwingEdtDemo {
    private final JFrame frame = new JFrame("Swing EDT demo");
    private final JLabel status = new JLabel("Ready");
    private final JLabel counter = new JLabel("Clicks: 0");
    private final JButton start = new JButton("Start");
    private final JButton cancel = new JButton("Cancel");
    private final JButton click = new JButton("Test click");
    private final JProgressBar progress = new JProgressBar(0, 100);

    private SwingWorker<Integer, Integer> current;
    private int clicks;

    private static void requireEdt() {
        if (!SwingUtilities.isEventDispatchThread()) {
            throw new IllegalStateException("UI access outside EDT");
        }
    }

    private void showWindow() {
        requireEdt();
        cancel.setEnabled(false);
        progress.setStringPainted(true);

        start.addActionListener(event -> startWork());
        cancel.addActionListener(event -> {
            if (current != null && !current.isDone()) {
                current.cancel(true);
            }
        });
        click.addActionListener(event -> {
            clicks++;
            counter.setText("Clicks: " + clicks);
        });

        JPanel controls = new JPanel(new FlowLayout(FlowLayout.LEFT));
        controls.add(start);
        controls.add(cancel);
        controls.add(click);
        controls.add(counter);

        JPanel content = new JPanel(new BorderLayout(10, 10));
        content.setBorder(BorderFactory.createEmptyBorder(12, 12, 12, 12));
        content.add(status, BorderLayout.NORTH);
        content.add(progress, BorderLayout.CENTER);
        content.add(controls, BorderLayout.SOUTH);

        frame.setDefaultCloseOperation(JFrame.DISPOSE_ON_CLOSE);
        frame.addWindowListener(new WindowAdapter() {
            @Override
            public void windowClosed(WindowEvent event) {
                if (current != null && !current.isDone()) {
                    current.cancel(true);
                }
            }
        });
        frame.setContentPane(content);
        frame.pack();
        frame.setLocationRelativeTo(null);
        frame.setVisible(true);
    }

    private void startWork() {
        requireEdt();
        if (current != null && !current.isDone()) {
            return;
        }

        start.setEnabled(false);
        cancel.setEnabled(true);
        progress.setValue(0);
        status.setText("Processing...");

        current = new SwingWorker<>() {
            @Override
            protected Integer doInBackground() throws Exception {
                int sum = 0;
                for (int step = 1; step <= 5; step++) {
                    if (isCancelled()) {
                        return sum;
                    }
                    Thread.sleep(300); // Simulate slow I/O, ONLY on worker thread.
                    sum += step;
                    publish(step * 20);
                }
                return sum;
            }

            @Override
            protected void process(List<Integer> values) {
                requireEdt();
                if (!isCancelled()) {
                    progress.setValue(values.get(values.size() - 1));
                }
            }

            @Override
            protected void done() {
                requireEdt();
                start.setEnabled(true);
                cancel.setEnabled(false);

                try {
                    // done() only runs after the worker finishes; does not block long.
                    int result = get();
                    progress.setValue(100);
                    status.setText("Completed, sum = " + result);
                } catch (CancellationException ex) {
                    status.setText("Canceled");
                } catch (InterruptedException ex) {
                    Thread.currentThread().interrupt();
                    status.setText("Interrupted while getting result");
                } catch (ExecutionException ex) {
                    status.setText("Error: "
                            + ex.getCause().getClass().getSimpleName());
                }
            }
        };
        current.execute();
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(() -> new SwingEdtDemo().showWindow());
    }
}
```

Compile and run with **Java 17 or later**, on a machine with a graphical interface:

```bash
javac -encoding UTF-8 SwingEdtDemo.java
java SwingEdtDemo
```

**Direct observation:** the window initially shows “Ready”, a 0% progress bar, and a disabled “Cancel” button. When clicking “Start”, the label shows “Processing...”, the progress bar advances, and clicking “Test click” still increments `Clicks`. Without cancellation or error, after roughly 1.5 seconds the label shows **“Completed, sum = 15”**, the progress bar reaches 100%, and “Start” is re-enabled. If “Cancel” is clicked, the label switches to **“Canceled”** when `done` runs. The program does not intentionally write anything to stdout.

The code compiles with public Swing APIs; runtime requirements are JDK 17+ and a non-headless desktop environment. Durations are approximate: thread scheduling and system load mean exact UI update timestamps are not guaranteed.

### Why Does the Example Maintain Proper Threading?

1. `main` only schedules a runnable on the EDT; the entire `JFrame` and its components are created in `showWindow()` on the EDT.
2. Swing listeners do very little work: toggling button states, incrementing a counter, launching a worker, or requesting cancellation.
3. `Thread.sleep(300)` lives inside `doInBackground()`, **not on the EDT**.
4. `publish(...)` only sends intermediate data; `process(...)` updates `JProgressBar` on the EDT.
5. `done()` runs on the EDT and restores controls even on error/cancellation; `get()` here retrieves an already-completed result.
6. Clicking “Start” again creates a **new** `SwingWorker`, because an old worker cannot be `execute()`d again.
7. When the window closes, `cancel(true)` requests cancellation so the worker can stop; here `Thread.sleep` responds to interruption. Real I/O tasks may need timeouts or closing sockets/streams explicitly.

### Practical Warning About `cancel(true)`

`cancel(true)` marks the task as canceled and **requests an interrupt** on the thread if running; it does not guarantee immediate termination of arbitrary I/O calls or computations. Background work must cooperate: check `isCancelled()`, respect `InterruptedException`, enforce timeouts, and close resources properly. `done()` still runs, and `get()` throws `CancellationException` for a canceled worker. Never use `Thread.stop()` to force-stop tasks.

## 7. Counter-Examples: Code That Freezes the UI

Inside a button handler, here are two classic mistakes:

```java
// Wrong: regular listeners run on the EDT.
button.addActionListener(event -> {
    Thread.sleep(2000); // Checked exception unhandled; also wrong thread.
    label.setText("Done");
});
```

This is an **intentionally broken snippet** illustrating the bug; `sleep` would also require handling `InterruptedException` to compile. Even with a try/catch wrapper, the task blocks the EDT for roughly 2 seconds.

```java
// Wrong even though worker runs in background: get() on EDT waits until completion.
button.addActionListener(event -> {
    SwingWorker<String, Void> worker = makeWorker();
    worker.execute();
    String result = worker.get(); // Checked exceptions + blocks EDT.
    label.setText(result);
});
```

This is also an **illustrative error snippet**; `makeWorker` and UI fields are assumed to exist, and `get` must handle exceptions. Fix it properly by retrieving the result in `done()` or a callback dispatched back to the EDT.

Another mistake is manually spawning `new Thread(() -> label.setText("Done")).start()`. This moves component mutation onto a background thread, violating Swing's threading rule. If you need a background thread outside `SwingWorker`, do the heavy work there and then use `SwingUtilities.invokeLater(() -> label.setText(...))` for the UI portion.

## 8. Can `javax.swing.Timer` Replace `SwingWorker`?

`javax.swing.Timer` is a still-supported API for firing scheduled events. A Swing Timer's `ActionListener` runs on the **EDT**, making it suitable for very short UI tasks such as updating a clock, blinking a caret, or checking when a repaint is needed. It is **not a heavy-work thread**.

Illustrative example inside a UI object created on the EDT:

```java
javax.swing.Timer timer = new javax.swing.Timer(1000, event -> {
    clockLabel.setText(java.time.LocalTime.now().toString());
});
timer.start();
```

This is a **code snippet**, assuming `clockLabel` already exists on the EDT. The callback updates the label very quickly and is appropriate here; replacing it with a network query or `Thread.sleep` would freeze the EDT just like a blocking button listener.

Distinguish `javax.swing.Timer` from `java.util.Timer`: `java.util.Timer` callbacks run on a Timer thread, **not the EDT**, so Swing components must not be mutated directly there. For periodic UI-only updates, Swing Timer is usually simpler.

| Need | Common Solution |
| --- | --- |
| Respond to a click, update a label or model immediately | Do brief work directly on the EDT |
| Open a window from `main`/another thread | `SwingUtilities.invokeLater` |
| File load / I/O / long computation, then update UI | `SwingWorker`, returning results via `process`/`done` |
| Background work managed by an `ExecutorService` | Run work in the executor, post UI results via `invokeLater` |
| Periodic UI clock update with a very short callback | `javax.swing.Timer` |
| Must synchronize with a very short EDT task from another thread | Consider `invokeAndWait`, check for deadlocks, and never call on the EDT |

## 9. Synchronizing Data Between Workers and the UI

“Only mutate components on the EDT” also applies to **the data displayed by components**:

- Do not share a mutable `ArrayList` or object between the EDT and a worker without a synchronization protocol. Prefer immutable data or hand-off copies per update.
- When displaying query results, a worker can return an immutable `List.copyOf(...)`; `done()` on the EDT decides how to add items to `DefaultListModel` or `DefaultTableModel`. In general, mutate Swing models bound to the UI on the EDT.
- Keep EDT work short: even on the "right thread," adding hundreds of thousands of rows to a `JTable` in a single callback can temporarily freeze the UI. Consider pagination, controlled batching, or an efficient table model.
- If the user starts request A then request B, A's result may arrive after B's. Use request IDs/generation IDs, cancellation, or validation conditions before displaying results. Never let stale results silently overwrite newer screens.
- `SwingWorker` safely publishes completed results, but that **does not automatically make arbitrary shared objects thread-safe**. Never pass component references to a worker for it to mutate directly.

A maintainable pattern cleanly separates three steps: **read inputs on the EDT → compute/I/O with captured data in the worker → apply results on the EDT**. UI components may still be alive or already closed when results arrive; check window lifecycle if results come from a long-lived executor.

## 10. Error Handling, Window Closing, and Stable UX

Background tasks can fail due to network errors, missing files, timeouts, or bad data. If controls are re-enabled only in the success branch, the UI gets stuck in a “Processing” state. Therefore, place **control state restoration** inside `done()` or an equivalent completion block.

- `ExecutionException` from `get()` wraps the exception thrown by `doInBackground`. Use `getCause()` to inspect the root cause; do not expose raw stack traces or sensitive data to end users.
- `CancellationException` is a normal branch when the user cancels; do not confuse it with server errors.
- `InterruptedException` in a worker should be respected: propagate it, restore interrupt status when appropriate, stop remaining work, and clean up resources.
- `done()` runs on the EDT, so avoid heavy logging, extra data loading, network requests, or blocking calls inside it.
- When closing a window, stop associated Timers, request cancellation of workers, or release subscriptions/callbacks retaining UI references. For tasks shared across screens, cancel only if the closing screen truly owns the task.
- Do not use `System.exit(...)` as a default way to deal with a running worker. Explicit task ownership and lifecycle design is far easier to manage.

### Keep Swing Callbacks Short

Even when heavy algorithms run in `doInBackground`, `process` and `done` callbacks can bottleneck if they manipulate too many components or run large loops. Precompute as much as possible in the worker; on the EDT, apply only ready-to-use results with minimal updates.

Long-lived resources such as application-owned `ExecutorService`s should be shut down with the application lifecycle. Do not allocate a new unbounded executor on every button click and forget it; when using `SwingWorker`, likewise avoid spawning unbounded concurrent workers for the same event.

## 11. How to Test EDT Usage and Responsiveness Properly

### Behavioral Testing

1. Launch the app and click “Start”; while progress advances, repeatedly click “Test click”. **The counter continuing to increment** proves the EDT is still processing events.
2. Click “Cancel”; verify the UI restores buttons and shows canceled status. Click “Start” again to confirm a fresh worker is created.
3. Test a background task that throws `IOException` or a controlled error; verify `done` restores the UI, shows a safe error message, and does not leave buttons locked.
4. Test slower-than-normal tasks, network timeouts, closing the window early, and rapid repeated clicks.
5. Use logging with thread names or `SwingUtilities.isEventDispatchThread()` at key checkpoints to confirm `doInBackground` does not run on the EDT and `process`/`done` do run on the EDT.

### Technical Testing

- For tests in a GUI environment, you can create and read Swing state inside `SwingUtilities.invokeAndWait(...)` **from a non-EDT test thread**, ensuring the test does not wait on a worker by blocking the EDT.
- On headless CI, test worker business logic decoupled from the UI. Visual Swing tests require a graphical environment or an appropriate UI testing setup.
- Do not rely on fixed sleep timings to prove EDT correctness. Machines differ in speed; synchronize tests on events or completion state with reasonable timeouts.
- When debugging a frozen app, inspect a thread dump: the EDT may be blocked waiting on `Future.get()`, a synchronized lock, I/O, or long computation. Fix the blocking source instead of adding `repaint()`.

## 12. Common Mistakes and Fixes

| Error | Symptom | Fix |
| --- | --- | --- |
| Creating `JFrame` and mutating components directly in `main` | Possible wrong-thread access | Initialize Swing via `invokeLater` |
| Calling I/O, `Thread.sleep`, or heavy computation in `actionPerformed` | UI freezes, slow repaints | Move to `SwingWorker.doInBackground` |
| Using `invokeLater` to run a slow loop | Still blocks the EDT | Post only UI updates, keep computation in a worker |
| Updating `JLabel`/`JTable` from a background thread | Races, inconsistent rendering | Use `process`/`done` or `invokeLater` |
| Calling `worker.get()` while worker runs on the EDT | Freezes UI | Retrieve result in `done` |
| Reusing a single `SwingWorker` across multiple clicks | Does not rerun as expected | Create a new worker per run |
| Treating each `publish` as a one-to-one UI event | Missing or coalesced updates | Process the entire `List<V>` received in `process` |
| Mutating a Swing model concurrently from a worker | Data race between model and UI | Snapshot data and update models on the EDT |
| Using `javax.swing.Timer` for heavy processing | Timer callback freezes EDT | Keep Timer short; move slow work to a worker |
| Calling `invokeAndWait` while on the EDT | Invalid call, deadlock risk | Call directly if already on EDT; use `invokeLater` for async |
| Canceling task without handling `CancellationException` | UI reports bogus error or fails to recover | Handle cancellation in `done`; cooperate with interrupts in worker |
| Stale request result arrives after newer request | Screen displays outdated data | Attach generation IDs, check state before applying |

## 13. Quick Self-Check Scenarios

**Scenario A.** A “Load report” button makes a 4-second HTTP call. The button must update its state while the app stays interactive.  
**Approach:** read parameters on the EDT; disable the “Load” button on the EDT; execute HTTP inside `doInBackground` with a timeout; publish progress if available; use `done` to update the UI, re-enable the button, and handle errors.

**Scenario B.** A background thread finishes analyzing an image and wants to display the result on a `JLabel`.  
**Approach:** process pixels in the worker; deliver the result object via `done` or `SwingUtilities.invokeLater`; update `JLabel` on the EDT. Never call `label.setIcon(...)` directly from the background thread.

**Scenario C.** Update a clock label on a window every second, with no slow work involved.  
**Approach:** `javax.swing.Timer` with a short listener running on the EDT. Stop the Timer when the screen no longer uses it.

**Scenario D.** From a background thread, ensure the EDT has completed a tiny update before proceeding.  
**Approach:** `invokeAndWait` can be used if synchronization is truly needed, the caller is not the EDT, and it holds no locks that could deadlock; if you only want to notify results, `invokeLater` is more convenient.

## 14. Official API Documentation

- [`SwingUtilities` — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/SwingUtilities.html): `invokeLater`, `invokeAndWait`, `isEventDispatchThread`.
- [`SwingWorker` — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/SwingWorker.html): `doInBackground`, `publish`/`process`, `done`, `setProgress`, `cancel`, `get`.
- [`EventQueue` — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/EventQueue.html): event queue and AWT/Swing event dispatch.
- [`javax.swing.Timer` — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/Timer.html): periodic callbacks on the EDT.
- [`JComponent` — Java SE](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/JComponent.html): usage rules and documented thread-safe exceptions.

**Guiding rule:** *UI on the EDT, heavy work in the background, results back on the EDT*. Whenever you write a Swing handler, ask yourself: “How long will this code run, does it wait on I/O or locks, and are all component mutations happening on the EDT?”