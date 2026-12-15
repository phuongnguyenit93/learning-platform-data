# Keeping AWT and Swing Updates on the Event Dispatch Thread

## 1. Why Does a Java UI Need a Dedicated Event-Handling Thread?

In a Java desktop application using AWT/Swing, most operations touching **the component tree, visual state, component-bound models, mouse/keyboard responses, layout, and repainting** must execute on the **Event Dispatch Thread (EDT)**, AWT's event-dispatching thread.

The rule emphasized in modern Java `javax.swing` documentation is: **Swing is generally not thread-safe; unless an API explicitly documents thread-safe support, all operations accessing Swing components and related objects must run on the EDT.** Code that appears to work in quick tests is not guaranteed to be safe if it updates components from a background thread.

The AWT EventQueue queues tasks and events so the EDT processes them sequentially:

~~~text
Event sources: button click, mouse, keyboard, calls from background threads
                              │
                              v
                    AWT EventQueue
                              │
                    processed sequentially
                              v
            Event Dispatch Thread (EDT)
       ┌───────────────────────────────────┐
       │ ActionListener / Swing Timer      │
       │ Update JLabel, JTable, JButton    │
       │ Update model and request repaint  │
       └───────────────────────────────────┘
                              │
               offload long tasks to workers
                              v
                  Background thread(s)
              I/O, data loading, computation
                              │
                 hand results back to EDT
~~~

When the EDT is busy running a slow `ActionListener` or `Runnable`, it cannot dispatch subsequent events. Common symptoms include a frozen window, unresponsive buttons, stalled progress rendering, or sluggish window closing.

**Applicability:** The EDT rule remains valid in Java 17, 21, 25, and current releases; it is not knowledge limited to Java 9. Since the Java 9 module system, Java GUI APIs reside in the standard `java.desktop` module. A named module may need:

~~~java
module demo.desktop {
    requires java.desktop;
}
~~~

This is a `module-info.java` example for modular projects; it is not required when running simple programs on the classpath as in the examples below.

## 2. Data Ownership Rule: Compute in Background, Touch UI on the EDT

Distinguish three groups of work:

| Task | Appropriate thread | Reason |
| --- | --- | --- |
| Constructing and showing `JFrame`, attaching listeners, configuring components | EDT | The UI tree belongs to Swing, which is not thread-safe. |
| Updating `JLabel.setText`, `JButton.setEnabled`, `JProgressBar.setValue` | EDT | Prevents race conditions on UI state. |
| Adding rows to a `DefaultTableModel` bound to `JTable`, firing model events | EDT | Swing listeners can react immediately and mutate the UI. |
| Painting graphics in `paintComponent(Graphics)` | Swing's painting cycle | Never invoke painting directly from a worker. |
| Database queries, HTTP requests, reading large files, compression, decoding, long computations | Background thread | Avoids blocking the EDT so UI stays responsive. |
| Displaying results from a worker | Hand back to EDT | Component state is modified on its owning thread. |
| Simple state checks or changing label text on a click | EDT | Extremely short work needs no background thread. |

Easy rule to remember: **the EDT owns UI state; workers handle heavy work; results cross over via queues/callbacks with clear boundaries.**

Methods with explicit thread-safe contracts (such as certain `repaint` calls) are exceptions specific to those methods; they **do not** make all setters, models, and Swing logic automatically thread-safe. Never assume a method is thread-safe simply because its name starts with `get`.

## 3. Creating the UI on the Right Thread Right from `main`

The thread running `main` is not automatically the EDT. Defer UI creation and display using `SwingUtilities.invokeLater` or `EventQueue.invokeLater`.

~~~java
import javax.swing.JFrame;
import javax.swing.JLabel;
import javax.swing.SwingUtilities;

public final class HelloEdt {
    private static void createAndShow() {
        JFrame frame = new JFrame("EDT");
        frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        frame.add(new JLabel("UI created on the EDT"));
        frame.setSize(360, 120);
        frame.setLocationRelativeTo(null);
        frame.setVisible(true);
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(HelloEdt::createAndShow);
    }
}
~~~

Save as `HelloEdt.java`; on a machine with a desktop/GUI:

~~~bash
javac -encoding UTF-8 HelloEdt.java
java HelloEdt
~~~

The result is a Swing window displaying a label, with no stdout. This is a **GUI program**: on a headless server/container, creating a `JFrame` throws `HeadlessException`. Headless does not mean the EDT ceases to exist; lightweight Swing components and the event queue can still be used to test work handoff.

AWT equivalent if preferred:

~~~java
java.awt.EventQueue.invokeLater(HelloEdt::createAndShow);
~~~

Use this line as a replacement for the call inside `main`; it is not a separate standalone program.

## 4. `invokeLater`, `invokeAndWait`, and Thread Checks

### 4.1. `SwingUtilities.invokeLater(Runnable)`: queueing a short task onto the EDT

~~~java
// Placed inside a callback that received a result from a background thread.
String finalText = "Finished loading";
SwingUtilities.invokeLater(() -> statusLabel.setText(finalText));
~~~

The snippet assumes `statusLabel` was created on the EDT and remains valid when the callback executes. `finalText` is an immutable value passed across; never share a mutable buffer that a worker continues modifying.

- `invokeLater` can be called from any thread. It **queues asynchronously** without waiting for the UI update to finish.
- If called while already on the EDT, the `Runnable` is still queued for a later turn rather than executing inline. This helps when you need current listeners/models to finish before updating the UI again.
- Tasks posted to the EDT must be short. Posting a heavy loop inside `invokeLater` still freezes the application.
- If the `Runnable` throws an uncaught exception, it occurs on the EDT; the submitting thread does not receive that exception synchronously.

Avoid flooding `invokeLater` thousands of times for every byte or tiny fraction of a percent. Coalesce progress and throttle notification frequency so the EDT event queue is not overwhelmed.

### 4.2. `SwingUtilities.invokeAndWait(Runnable)`: waiting for an EDT task to finish

~~~java
// Illustrative snippet called from a thread OTHER than the EDT.
SwingUtilities.invokeAndWait(() -> statusLabel.setText("Ready"));
// Calling thread resumes only after the runnable finishes on the EDT.
~~~

This method can throw `InterruptedException` and `InvocationTargetException`; real code must handle or declare `throws` appropriately. It **blocks the calling thread** until the EDT finishes running the task. Never call it from the EDT: AWT's `EventQueue.invokeAndWait` throws an error because the EDT cannot wait on itself. Also avoid calling it while holding a lock that the EDT may need, as that easily deadlocks.

For routine UI updates, `invokeLater` or `SwingWorker` is usually better. Reserve `invokeAndWait` for integration points genuinely requiring synchronous completion, such as tests or initialization from a non-EDT thread.

### 4.3. Checking EDT ownership

~~~java
if (!SwingUtilities.isEventDispatchThread()) {
    throw new IllegalStateException("UI update must run on EDT");
}
statusLabel.setText("Displaying");
~~~

In AWT, `EventQueue.isDispatchThread()` provides the corresponding check for the event queue context. The snippet above is **illustrative only** and assumes a previously created `statusLabel`.

A UI helper designed to accept calls from multiple threads can route transparently:

~~~java
static void onEdt(Runnable action) {
    if (SwingUtilities.isEventDispatchThread()) {
        action.run();
    } else {
        SwingUtilities.invokeLater(action);
    }
}
~~~

Note that this helper has **different timing semantics**: on the EDT it runs immediately, whereas from a worker it runs later. Use it only when the helper's contract permits both; if you always want execution deferred to the next event turn, call `invokeLater` directly.

## 5. Why Can the UI Still Freeze Even When Every Setter Runs on the EDT?

Putting everything on the EDT is **necessary**, not **sufficient**. The EDT must return quickly after each event.

**Incorrect** example:

~~~java
// Illustrative snippet inside a JButton ActionListener (which already runs on the EDT).
button.addActionListener(event -> {
    // WRONG: simulating a slow API/wait directly on the EDT.
    try {
        Thread.sleep(3_000);
    } catch (InterruptedException ex) {
        Thread.currentThread().interrupt();
    }
    statusLabel.setText("Done");
});
~~~

For three seconds, buttons, menus, repaints, and new input cannot be processed normally; the user sees a frozen UI. Wrapping this block in `SwingUtilities.invokeLater` **does not fix the problem** because it still executes on the EDT.

Similar causes include synchronous HTTP calls, reading large files, calling `Future.get()` to wait for a worker, `Thread.join()`, `CountDownLatch.await()`, waiting on database locks, CPU-heavy loops, or entering a `synchronized` block contended by another thread.

The solution is to let a worker handle the time-consuming work, then perform concise UI updates in `process`/`done` (section 6).

## 6. Complete GUI Example with `SwingWorker`: Background Work, EDT Updates

`javax.swing.SwingWorker<T,V>` helps run a long-lived task and feed state back to the UI.

| Method | Execution thread | Usage |
| --- | --- | --- |
| `execute()` | Usually called from EDT; schedules execution and returns immediately | Invoke exactly once per `SwingWorker` instance. |
| `doInBackground()` | Worker thread | Perform I/O, computation, produce result `T`; **never touch Swing components**. |
| `publish(V...)` | Called from worker | Send intermediate chunks; SwingWorker may coalesce multiple calls. |
| `process(List<V>)` | EDT | Receive published chunks and update labels/progress/models. |
| `setProgress(int)` | Can be called from worker with 0–100 | Fires bound property `progress`; listeners run on EDT; updates may be coalesced. |
| `done()` | EDT | Retrieve final result, handle errors/cancellation, re-enable buttons, update status. |
| `get()` | Blocks caller if task is unfinished | Never call `get()` to wait inside an EDT listener; inside `done()` the task is already finished so reading result and catching exceptions is safe. |
| `cancel(true)` | Callable when user cancels | Marks cancelled and attempts interrupt; background work must cooperate to stop, as not all I/O stops automatically. |

### 6.1. Practice program with Start/Cancel buttons

Save with the exact filename `ProgressWindow.java`:

~~~java
import java.awt.BorderLayout;
import java.util.List;
import java.util.concurrent.CancellationException;
import java.util.concurrent.ExecutionException;
import javax.swing.JButton;
import javax.swing.JFrame;
import javax.swing.JLabel;
import javax.swing.JPanel;
import javax.swing.JProgressBar;
import javax.swing.SwingUtilities;
import javax.swing.SwingWorker;

public final class ProgressWindow {
    private JButton startButton;
    private JButton cancelButton;
    private JLabel status;
    private JProgressBar progressBar;
    private SwingWorker<String, Integer> worker;

    private void createAndShow() {
        JFrame frame = new JFrame("Swing + EDT");
        frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);

        startButton = new JButton("Start");
        cancelButton = new JButton("Cancel");
        cancelButton.setEnabled(false);
        status = new JLabel("Ready");
        progressBar = new JProgressBar(0, 100);
        progressBar.setStringPainted(true);

        startButton.addActionListener(e -> startWork());
        cancelButton.addActionListener(e -> {
            if (worker != null) {
                worker.cancel(true);
            }
        });

        JPanel controls = new JPanel();
        controls.add(startButton);
        controls.add(cancelButton);

        frame.add(status, BorderLayout.NORTH);
        frame.add(progressBar, BorderLayout.CENTER);
        frame.add(controls, BorderLayout.SOUTH);
        frame.pack();
        frame.setLocationRelativeTo(null);
        frame.setVisible(true);
    }

    private void startWork() {
        startButton.setEnabled(false);
        cancelButton.setEnabled(true);
        progressBar.setValue(0);
        status.setText("Working");

        worker = new SwingWorker<>() {
            @Override
            protected String doInBackground() throws Exception {
                for (int value = 10; value <= 100; value += 10) {
                    if (isCancelled()) {
                        return "Cancelled";
                    }
                    Thread.sleep(120);
                    publish(value);
                }
                return "Completed";
            }

            @Override
            protected void process(List<Integer> chunks) {
                progressBar.setValue(chunks.get(chunks.size() - 1));
            }

            @Override
            protected void done() {
                try {
                    status.setText(get());
                } catch (CancellationException e) {
                    status.setText("Cancelled");
                } catch (InterruptedException e) {
                    Thread.currentThread().interrupt();
                    status.setText("Interrupted");
                } catch (ExecutionException e) {
                    status.setText("Error: "
                            + e.getCause().getClass().getSimpleName());
                } finally {
                    startButton.setEnabled(true);
                    cancelButton.setEnabled(false);
                }
            }
        };
        worker.execute();
    }

    public static void main(String[] args) {
        SwingUtilities.invokeLater(
                () -> new ProgressWindow().createAndShow());
    }
}
~~~

On a machine with a GUI:

~~~bash
javac -encoding UTF-8 ProgressWindow.java
java ProgressWindow
~~~

Steps and observable behavior (not stdout):

1. Run the program; the window shows the label "Ready", progress bar at 0%, "Start" enabled, and "Cancel" disabled.
2. Click "Start". Start disables, Cancel enables. The worker runs its short loop **on a background thread**, sending progress via `publish`.
3. `process` runs on the EDT, reads the last item of the batch, and updates the progress bar. The bar advances smoothly while the UI remains interactive.
4. On completion, `done` runs on the EDT, calls `get()` to retrieve "Completed", re-enables Start, and disables Cancel.
5. Clicking "Cancel" calls `cancel(true)` to request termination, `get()` inside `done` throws `CancellationException`, and the UI shows "Cancelled". Progress already received stays on the bar as work reported so far, not as a measure of total completion.

**Why does this program respect thread boundaries?** `createAndShow` and the `ActionListener` callbacks run on the EDT. `doInBackground` never calls `status.setText` or `progressBar.setValue`, only computing and calling `publish`. `process`/`done` are `SwingWorker` callbacks guaranteed to run on the EDT, so UI state updates live there.

`Thread.sleep(120)` in the example merely simulates slow work on the **worker**, not an efficient pattern for real tasks. Replace it with real computation or I/O that supports timeouts or cancellation.

### 6.2. Practical considerations in real applications

- A `SwingWorker` instance can be `execute()`d **only once**. For subsequent runs, instantiate a new worker, as `startWork()` does.
- `publish/process` uses **coalescing**: multiple published items can be batched into one `process` callback. Use it only when intermediate state can be merged (like the latest percentage), or iterate over every element in the list when each item is required data.
- `setProgress` fits 0–100 values with a `PropertyChangeListener`. SwingWorker property listeners run on the EDT, making it safe to update `JProgressBar` there.
- `cancel(true)` sets the cancel flag and may interrupt the thread; non-interruptible I/O still requires explicit timeouts or closing underlying resources. Never use `Thread.stop()` or forcibly tamper with the EDT.
- When a worker throws an exception, `get()` throws `ExecutionException`; the original cause is `getCause()`. Never swallow errors and display "success."
- `done()` still runs when cancelled; distinguish `CancellationException` from execution failures. Never call `get()` from the EDT before the worker completes, or the UI will lock up.
- If the screen closes, define a policy to cancel work and ignore stale callbacks; prevent an old task from overwriting a newer task's results. Use a generation ID or check active-task identity before applying updates.
- In this example, `worker` and widget fields are accessed solely by the EDT, so making every component field `volatile` is unnecessary. If application state is also read by workers, use safe handoff mechanisms, immutable snapshots, or proper synchronization.

## 7. Headless Verification of EDT Rules Without Opening a Window

This standalone program runs on headless machines. It constructs a lightweight `JLabel` on the EDT, executes `doInBackground` off the EDT, updates the label in `done` on the EDT, and lets the **main thread** (not the EDT) wait on a `CountDownLatch`.

Save as `EdtThreadCheck.java`:

~~~java
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutionException;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicReference;
import javax.swing.JLabel;
import javax.swing.SwingUtilities;
import javax.swing.SwingWorker;

public final class EdtThreadCheck {
    public static void main(String[] args) throws Exception {
        CountDownLatch finished = new CountDownLatch(1);
        AtomicReference<Throwable> failure = new AtomicReference<>();

        SwingUtilities.invokeAndWait(() -> {
            JLabel status = new JLabel("Waiting");
            SwingWorker<String, Void> worker = new SwingWorker<>() {
                @Override
                protected String doInBackground() {
                    if (SwingUtilities.isEventDispatchThread()) {
                        throw new IllegalStateException("Background ran on EDT");
                    }
                    return "Completed";
                }

                @Override
                protected void done() {
                    try {
                        if (!SwingUtilities.isEventDispatchThread()) {
                            throw new IllegalStateException("done() not on EDT");
                        }
                        status.setText(get());
                        System.out.println("Background outside EDT: true");
                        System.out.println("done on EDT: "
                                + SwingUtilities.isEventDispatchThread());
                        System.out.println("Label: " + status.getText());
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        failure.set(e);
                    } catch (ExecutionException | RuntimeException e) {
                        failure.set(e);
                    } finally {
                        finished.countDown();
                    }
                }
            };
            worker.execute();
        });

        if (!finished.await(10, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Timed out");
        }
        if (failure.get() != null) {
            throw new AssertionError("Worker failed", failure.get());
        }
    }
}
~~~

Compile and run (quoting the system property so the command works in PowerShell too):

~~~bash
javac -encoding UTF-8 EdtThreadCheck.java
java "-Djava.awt.headless=true" EdtThreadCheck
~~~

Exact stdout on Java 17+:

~~~text
Background outside EDT: true
done on EDT: true
Label: Completed
~~~

Notice two boundaries: `SwingUtilities.invokeAndWait` is called by the **main thread** to wait for initialization on the EDT; `CountDownLatch.await` is also called by the main thread. No wait call blocks the EDT. `AtomicReference` passes any EDT callback failure back to the test thread so assertions never silently pass.

This headless check verifies only threading and lifecycle rules. It does not prove layout, mouse handling, or painting of a real window; those require testing on a graphical desktop.

## 8. Periodic Updates: Choosing the Right Timer

`javax.swing.Timer` dispatches `ActionEvent` to listeners **on the EDT**, ideal for small periodic tasks such as clock updates, toggling colors/labels, or simple UI animations.

~~~java
// Illustrative snippet inside a UI init method running on the EDT.
javax.swing.Timer timer = new javax.swing.Timer(1_000, e -> {
    clockLabel.setText(java.time.LocalTime.now().toString());
});
timer.start();
~~~

This is an **illustrative snippet** because it expects a GUI-created `clockLabel`. Call `timer.stop()` when no longer needed, such as when closing the screen.

Do not confuse `javax.swing.Timer` with `java.util.Timer` or `java.util.concurrent.ScheduledExecutorService`: callbacks from the latter two do not run on the EDT automatically, so you must hand UI updates back to the EDT. Even with `javax.swing.Timer`, keep callbacks fast; using a Swing timer for HTTP calls or database queries freezes the UI.

For frequent animations, pick a reasonable refresh interval; the EDT is not meant for tight infinite loops.

## 9. Models, Layout, and Painting Must Stay Consistent with the EDT

### 9.1. `JTable`, `JList`, `JTree`, and `Document`

A common bug is avoiding `JTable` directly while modifying `DefaultTableModel` from a background thread. Models fire events to `JTable`/listeners on **the thread that modified the model**; updating a model off-thread drives UI updates on the wrong thread.

~~~java
// Illustrative snippet called from a background thread with immutable rowData.
Object[] rowData = {"ID 42", "Completed"};
SwingUtilities.invokeLater(() -> tableModel.addRow(rowData));
~~~

Here `tableModel` is a `DefaultTableModel` **attached to a `JTable`**. Treat `rowData` as an immutable handoff; never keep mutating the array on the worker after scheduling. Better still, pass records/immutable DTOs or defensive copies when data has many fields.

The same applies to `ListModel`, `TreeModel`, `JTextArea`/`Document`, and listeners: unless an API explicitly states a special contract, modify UI-bound models on the EDT. Some `Document` implementations have internal locking, yet Swing notifications and interactions still follow specific threading contracts; never generalize that into freedom to edit text components from workers.

### 9.2. `repaint()` and `revalidate()` do not fix data races

`JComponent.repaint()` schedules a repaint; `revalidate()` schedules deferred layout recalculation. When adding/removing components or updating visual state, apply changes on the EDT and invoke the corresponding method:

~~~java
// Illustrative snippet running on the EDT.
panel.add(new javax.swing.JLabel("New item"));
panel.revalidate(); // request layout recalculation when needed
panel.repaint();    // request repaint when needed
~~~

`panel` is an existing container. Often setters or model events already trigger these updates, so calling both every time is unnecessary.

**Never call `paint(Graphics)` or `paintComponent(Graphics)` directly from a worker** to "force a redraw." For custom painting, store visual state using thread-safe handoff, request `repaint()`, and perform drawing when Swing calls `paintComponent`. `repaint()` returning does not mean painting has already completed.

Some `repaint`/`revalidate` calls are documented as thread-safe; that applies solely to **scheduling a layout or paint pass**, and does not legitimize calling `setText`, altering container children, or mutating models from background threads.

### 9.3. Never modify UI state inside painting callbacks

`paintComponent` should be fast, reading only prepared data and the supplied `Graphics`. Never make network calls, query databases, call `Thread.sleep`, or add/remove components inside painting methods; if state needs updating, do it in a separate EDT callback and request a repaint. This prevents redundant repaints and unpredictable re-entrancy.

## 10. Real-World Bugs and Diagnostics

| Symptom | Common cause | Diagnosis and fix |
| --- | --- | --- |
| Click button, window says "Not responding" | `ActionListener` performs I/O, `sleep`, or `get()` | Measure callback duration; move slow work to a worker; keep EDT handlers short. |
| Label occasionally fails to update, table throws index errors | Worker mutates component/model off EDT | Assert `isEventDispatchThread()` in update paths; move updates to `process`/`done` or `invokeLater`. |
| `invokeAndWait` hangs or throws | Called from EDT, or caller holds a lock needed by EDT | Never call from EDT; avoid lock/wait cycles; prefer async callbacks. |
| Worker finishes while UI still reads "Loading" | Result never posted back to EDT, or listener detached | Use `done`, inspect exceptions/cancellation, and reset screen state. |
| Progress bar jumps 20% then 60% | `publish/process` coalesced updates to save events | Apply the latest percentage; do not expect a 1:1 paint per publish. |
| Closing and reopening screen lets old result overwrite new content | Stale job callback arrives late | Cancel on screen exit, track task IDs, and ignore stale session results. |
| Window does not update after `add/remove` | Layout was not invalidated | Modify containers on the EDT; call `revalidate()` and `repaint()` as needed. |
| Even a 1-second timer freezes the UI | Timer callback runs heavy work on the EDT | Keep timer work to lightweight UI updates; offload heavy work to workers. |
| Running GUI in CI throws `HeadlessException` | Environment has no display | Use headless tests for threading logic; test windows in GUI environments. |
| Update does not appear immediately after `invokeLater` | `invokeLater` is asynchronous | Use test synchronization callbacks; never `sleep` on the EDT "waiting for repaint." |

### 10.1. Diagnostic tools

- At failure sites, log `Thread.currentThread().getName()` and `SwingUtilities.isEventDispatchThread()`. Thread names vary across JVMs; the boolean is the authoritative API check.
- For unresponsive apps, capture a thread dump with `jcmd <pid> Thread.print` or an equivalent monitor; inspect whether the EDT is stuck in network I/O, `Future.get`, locks, `sleep`, or loops. This diagnostic tool is supported on modern JDKs.
- In internal code, add a guard like `if (!SwingUtilities.isEventDispatchThread()) throw ...;` on critical UI update methods. This catches bugs early in testing, though it does not replace proper thread design.
- To test `SwingWorker` behavior, use a latch and `AtomicReference` as in section 7. Ensure the thread calling `await` **is not the EDT**, avoiding test self-deadlocks.
- Timing bugs are non-deterministic. Never rely on "it ran 10 times without crashing" as proof that off-EDT Swing access is safe.

## 11. Principles That Always Pay Off in Modern Java

1. **Initialize UI on the EDT:** wrap `JFrame` creation/showing in `SwingUtilities.invokeLater`.
2. **Update components/models only on the EDT:** any exception must come from explicit API docs, never guesswork.
3. **Keep event handlers short:** offload anything potentially blocking to the background.
4. **Pick the right tool:** `SwingWorker` for UI-bound long tasks; `javax.swing.Timer` for small periodic UI updates; `invokeLater` for one-shot handoffs.
5. **Never wait for workers on the EDT:** `get`, `join`, `await`, and blocking I/O freeze the interface.
6. **Hand off data safely:** workers produce immutable snapshots or independent results; the EDT updates widgets.
7. **Handle lifecycle properly:** errors, cancellation, window closing, late-finishing tasks, and duplicate jobs.
8. **Separate state updates from painting:** update state on the right thread, letting Swing call `paintComponent` after `repaint`.
9. **Read your toolkit's contract:** AWT/Swing uses the EDT; other GUI toolkits have their own threading models—do not blindly apply Swing's EDT rules everywhere.
10. **Test at both levels:** thread confinement can be tested headless; layout and user interaction need a real GUI.

## 12. Self-Check Questions

**Question 1.** Why can `SwingUtilities.invokeLater(() -> loadFromNetwork())` still freeze the application?

Because `loadFromNetwork()` still **executes on the EDT**. `invokeLater` only defers when it runs; it does not turn the inner logic into background work.

**Question 2.** Inside `SwingWorker`, may you call `label.setText(...)` in `doInBackground()`?

For nearly all Swing APIs, **no**. Pass data to `process` or `done`, which run on the EDT.

**Question 3.** Do `SwingWorker.publish(10)` followed by `publish(20)` always invoke `process` twice?

No. `SwingWorker` may coalesce multiple `publish` calls into one `process(List<V>)` callback; this is designed to prevent flooding the event queue.

**Question 4.** Why is calling `get()` inside `done()` usually safe, whereas calling `get()` inside a "Load" button listener is dangerous?

`done` runs after the task completes so it can read results or catch exceptions/cancellation; calling `get` too early inside an EDT listener blocks the UI thread.

**Question 5.** May you call `invokeAndWait` from an `ActionListener`?

No. Standard Swing `ActionListener` callbacks already run on the EDT; calling `invokeAndWait` from the EDT causes an error and violates the contract.

**Question 6.** Why must `DefaultTableModel` be updated on the EDT even if you do not call setters on `JTable` directly?

The model fires events to Swing listeners and components; modifying it from a worker can execute UI events and logic on the wrong thread.

**Question 7.** If you call `repaint()` from a worker, can you also directly modify any component field from that worker?

No. A thread-safe `repaint` scheduling contract does not make the rest of Swing's component state or models thread-safe.

## Official API Documentation, Currently Applicable

- [Java SE 25 — `javax.swing` package and Swing Threading Policy](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/package-summary.html)
- [Java SE 25 — `SwingUtilities.invokeLater`, `invokeAndWait`, `isEventDispatchThread`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/SwingUtilities.html)
- [Java SE 25 — `java.awt.EventQueue`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/EventQueue.html)
- [Java SE 25 — `SwingWorker`, `doInBackground`, `process`, `done`, and `progress`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/SwingWorker.html)
- [Java SE 25 — `javax.swing.Timer`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/Timer.html)
- [Java SE 25 — `JComponent.revalidate` and `repaint`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/javax/swing/JComponent.html)
- [Java SE 25 — `java.desktop` Module](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/module-summary.html)
