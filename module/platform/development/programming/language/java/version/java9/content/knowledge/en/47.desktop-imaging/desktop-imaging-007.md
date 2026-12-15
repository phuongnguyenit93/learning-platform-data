# Taskbar: Icons, Progress, and Attention Requests in Java 9+

Since Java 9, the **`java.awt.Taskbar`** class in the `java.desktop` module allows Java desktop applications to interact with the operating system's task area: the **taskbar** on Windows, the **Dock** on macOS, or an equivalent shell feature on some Linux environments. Applications can update icons, attach badges, display progress, and request user attention without calling OS-specific APIs.

This lesson covers APIs that remain appropriate on modern JDKs, how to check feature support before calling them, a Swing example running on Java 17+, handling headless environments, and cross-platform testing. Taskbar integration is an **enhancement**: core application workflows must still function even if the OS lacks support.

## 1. Learning Outcomes and Scope

After this lesson, you will be able to:

1. Distinguish `Taskbar` from `JFrame`/`Window` and from the system tray.
2. Check `GraphicsEnvironment.isHeadless()`, `Taskbar.isTaskbarSupported()`, and individual `Taskbar.Feature` values.
3. Set an application icon or badge, understanding the difference between a window icon and an application icon.
4. Show **0–100%** progress, indeterminate, paused, or error states when supported by the platform.
5. Request attention for the **application** or **a window** without forcefully stealing focus or flashing continuously.
6. Build UI fallbacks, clear state upon completion, and test behavior across multiple operating systems.

Although the `Taskbar` API was added in Java 9, **that does not mean every feature works on every operating system**. A system may have a taskbar yet lack support for badges, progress, or attention in the way Java exposes them.

## 2. What Components Does Taskbar Have?

```text
Java Application (AWT / Swing)
        │
        ├── JFrame / Window:
        │      title, content, window icon
        │
        └── java.awt.Taskbar:
               application icon ──► image or badge
               progress         ──► 0..100 or window state
               attention        ──► flash/bounce depending on platform
                                ▼
                    Windows taskbar / macOS Dock /
                    equivalent supported task area
```

`Taskbar` is an **API aimed at integrating with the OS desktop shell**. It does not create a taskbar itself, guarantees no fixed screen placement, is not a Swing component painted inside a `JFrame`, and is not `SystemTray`. `SystemTray`/`TrayIcon` fits persistent icons in a system tray where supported; `Taskbar` represents the application or its windows in the task switcher/area.

Practical examples:

- File downloader: display completion percentage on the application or window icon.
- Data processor: mark a task as paused or failed (if window state is supported).
- Chat app: show an unread count badge; new messages can request attention.
- Image editor: display application icon and export progress.

**UX priority:** progress, errors, and alerts must still appear inside the application window itself; the taskbar only helps users check status while working in other windows.

## 3. Three Mandatory Support-Check Layers

Safe call order:

```java
if (GraphicsEnvironment.isHeadless()) {
    // No display/GUI device suitable for interactive UI.
} else if (!Taskbar.isTaskbarSupported()) {
    // Current platform does not provide Taskbar.
} else {
    Taskbar taskbar = Taskbar.getTaskbar();
    if (taskbar.isSupported(Taskbar.Feature.PROGRESS_VALUE)) {
        taskbar.setProgressValue(40);
    }
}
```

This is an **illustrative snippet inside a method**, requiring imports `java.awt.GraphicsEnvironment` and `java.awt.Taskbar`; a complete standalone program appears in section 8.

There are three separate questions:

| Check | Question answered | If false |
| --- | --- | --- |
| `GraphicsEnvironment.isHeadless()` | Is the process running without a GUI environment? | Do not create windows or call Taskbar |
| `Taskbar.isTaskbarSupported()` | Does the platform expose the Taskbar API at class level? | Fall back to Swing UI or appropriate logging |
| `taskbar.isSupported(Taskbar.Feature.X)` | Is **this specific feature** supported? | Skip the native call for that feature |

`Taskbar.getTaskbar()` can throw `HeadlessException` or `UnsupportedOperationException` in unsuitable environments. Check beforehand and degrade gracefully if the native API still rejects the call. `Taskbar.isTaskbarSupported() == true` **does not prove** every `Feature` is supported.

On CI, containers, servers, and certain remote desktop sessions, headless mode is common. GUI programs should avoid constructing `JFrame` there. To test non-GUI logic, use a self-test or unit tests without opening windows.

## 4. `Taskbar.Feature` Reference: Choosing the Right Feature

| Feature | Related API | Scope |
| --- | --- | --- |
| `ICON_IMAGE` | `setIconImage(Image)` | **Application** icon |
| `ICON_BADGE_TEXT` | `setIconBadge(String)` | Text badge |
| `ICON_BADGE_NUMBER` | `setIconBadge(String)` | Numeric badge |
| `ICON_BADGE_IMAGE_WINDOW` | `setWindowIconBadge(Window, Image)` | Image badge for a specific window |
| `PROGRESS_VALUE` | `setProgressValue(int)` | **Application** progress |
| `PROGRESS_VALUE_WINDOW` | `setWindowProgressValue(Window, int)` | Progress for a specific window |
| `PROGRESS_STATE_WINDOW` | `setWindowProgressState(Window, State)` | Progress state for a specific window |
| `USER_ATTENTION` | `requestUserAttention(boolean, boolean)` | Attention request for the application |
| `USER_ATTENTION_WINDOW` | `requestWindowUserAttention(Window)` | Attention request for a window |
| `MENU` | `setMenu(PopupMenu)`, `getMenu()` | Context menu on the application icon |

There is no application-level `PROGRESS_STATE` in `Taskbar.Feature`: states `NORMAL`, `PAUSED`, `ERROR`, `INDETERMINATE`, and `OFF` apply via **`PROGRESS_STATE_WINDOW`**. To show a percentage on the application icon, use `PROGRESS_VALUE`. To show a state such as "paused" on a window, you need `PROGRESS_STATE_WINDOW`.

**Application-level vs. window-level:** an app may open multiple `JFrame` windows. The platform may group them under one taskbar entry, so what appears when multiple windows report progress simultaneously depends on the OS. Choose one primary source of state and report consistently rather than letting windows compete.

## 5. Application Icon and Badges

### 5.1 `JFrame` icon vs. Taskbar icon

```java
BufferedImage icon = new BufferedImage(64, 64, BufferedImage.TYPE_INT_ARGB);
// Paint the icon with Graphics2D or load an image from app resources.
frame.setIconImage(icon); // Window icon
if (taskbar.isSupported(Taskbar.Feature.ICON_IMAGE)) {
    taskbar.setIconImage(icon); // Application icon in taskbar/Dock
}
```

This illustrative snippet assumes `frame` and `taskbar` are initialized. `JFrame.setIconImage` sets only the **window's** icon; it is not guaranteed to change the Dock/application icon on all operating systems. `Taskbar.setIconImage` targets the **application**, and may be unsupported where the icon is fixed by a launcher or installer package.

When using real image assets:

- Prefer PNGs in application resources with good resolution and alpha transparency; supply appropriate sizes or let the UI toolkit scale them.
- Verify results across different display pixel densities; upscaled 16×16 icons look jagged.
- Keep the icon consistent with the app's launcher/installer. Depending on the OS, the displayed icon may come from the package bundle or launcher metadata.
- Never call `getResource(...)` without checking for `null` when loading assets; a wrong path will fail before Taskbar is even invoked.

### 5.2 Numeric or text badges

```java
if (taskbar.isSupported(Taskbar.Feature.ICON_BADGE_TEXT)) {
    taskbar.setIconBadge("NEW");
} else if (taskbar.isSupported(Taskbar.Feature.ICON_BADGE_NUMBER)) {
    taskbar.setIconBadge("3");
}

// Once the user has handled the notifications:
if (taskbar.isSupported(Taskbar.Feature.ICON_BADGE_TEXT)
        || taskbar.isSupported(Taskbar.Feature.ICON_BADGE_NUMBER)) {
    taskbar.setIconBadge(null);
}
```

This is an illustrative method snippet. `setIconBadge(null)` **hides the badge** per the API documentation. Some platforms accept only numeric strings; if only `ICON_BADGE_NUMBER` is supported, pass `"3"`—do not pass `"NEW"` expecting the platform to interpret it. Both numbers and text can be constrained in length, placement, or styling; never use a badge as the sole status indicator.

A window image badge is a different feature: `ICON_BADGE_IMAGE_WINDOW` with `setWindowIconBadge(window, image)`. Do not confuse this badge with `setIconImage(...)`, which replaces the base application icon.

## 6. Percentage Progress: Conversion and Display

`setProgressValue(int)` and `setWindowProgressValue(Window, int)` take **0–100** representing a percentage. Values **outside this range turn off the progress indicator** per the API docs; do not pass `-1` expecting an "indeterminate busy" animation. Indeterminate mode is `Taskbar.State.INDETERMINATE` at the **window level** and works only when `PROGRESS_STATE_WINDOW` is supported.

Converting business progress to UI percentages:

```java
static int percent(long finished, long total) {
    if (total <= 0) return -1;             // Total unknown
    if (finished <= 0) return 0;
    if (finished >= total) return 100;
    return (int) Math.round(100.0 * finished / total);
}
```

This is an illustrative method; the complete program uses the same formula and tests it. For example, `finished=1`, `total=8` returns **13%** after rounding; `finished=8`, `total=8` returns **100%**. Only use a total if the unit count is reliably known. When multiple phases have different weights, compute weighted overall progress rather than adding unweighted percentages.

| Scenario | In-window UI | Taskbar if supported |
| --- | --- | --- |
| Known total, 25% done | `JProgressBar` at 25% | `PROGRESS_VALUE_WINDOW` or `PROGRESS_VALUE` → 25 |
| Unknown total | Spinner or indeterminate `JProgressBar` | `PROGRESS_STATE_WINDOW` → `INDETERMINATE` |
| Paused | "Paused" text | `PROGRESS_STATE_WINDOW` → `PAUSED` |
| Error | Error message and recovery action | `PROGRESS_STATE_WINDOW` → `ERROR` |
| Finished/cancelled | Show final outcome | Clear progress with a value outside 0–100 or `State.OFF` |

If the platform supports **window** progress, the usual pattern is setting `Taskbar.State.NORMAL` (when state is supported) and then setting the percentage with `setWindowProgressValue`. If only `PROGRESS_VALUE` is supported, display **application** progress. Keeping 100% visible briefly lets the user see completion, after which native progress should be cleared so the icon does not stay stuck at 100%.

## 7. Window States and Attention Requests

`Taskbar.State` constants:

| State | Meaning | Example |
| --- | --- | --- |
| `OFF` | Stop/hide progress indicator | Task completed or cancelled |
| `NORMAL` | Normal determinate progress | Downloading 40% |
| `INDETERMINATE` | Working without a known percentage | Contacting service before total size is known |
| `PAUSED` | Progress paused | User clicked Pause |
| `ERROR` | Error occurred in task | Sync failed |

Setting window progress state:

```java
if (taskbar.isSupported(Taskbar.Feature.PROGRESS_STATE_WINDOW)) {
    taskbar.setWindowProgressState(frame, Taskbar.State.INDETERMINATE);
}
// Once progress is known, switch back to NORMAL and update the value.
if (taskbar.isSupported(Taskbar.Feature.PROGRESS_STATE_WINDOW)) {
    taskbar.setWindowProgressState(frame, Taskbar.State.NORMAL);
}
if (taskbar.isSupported(Taskbar.Feature.PROGRESS_VALUE_WINDOW)) {
    taskbar.setWindowProgressValue(frame, 65);
}
```

This is an illustrative snippet; the two features must be checked **independently**. Switching from `INDETERMINATE` to a determinate state can reset previously set values, so update the percentage **after** changing the state. Window effects require that the `Window` can be represented on the taskbar; it must be displayable/visible and accepted by the platform.

### Requesting attention

```java
if (taskbar.isSupported(Taskbar.Feature.USER_ATTENTION_WINDOW)) {
    taskbar.requestWindowUserAttention(frame);
} else if (taskbar.isSupported(Taskbar.Feature.USER_ATTENTION)) {
    taskbar.requestUserAttention(true, false);
}
```

This **requests** the OS to highlight the application or window. The OS may flash or bounce the icon, or do nothing if the app is already active, notifications are restricted, or animations are disabled by the user. `critical=true` marks an urgent application-level request; it still does not guarantee focus stealing.

`requestUserAttention(enabled, critical)` has two flags:

- `enabled=true`: begin requesting attention.
- `enabled=false`: withdraw the attention request on platforms supporting cancellation.
- `critical=true`: high-importance notification; reserve for impactful issues rather than routine progress.

Some operating systems clear the effect once the user activates the app; elsewhere you must call again with `enabled=false`. Attention effects are **not modal dialogs** and are not guaranteed to be noticed. Once the user addresses the issue, update the badge and in-window state per product flow.

Avoid repeatedly calling `frame.toFront()` or `frame.requestFocus()` to grab attention: doing so steals focus, annoys users, or gets blocked by the OS. Trigger attention only on meaningful events (new messages, sync failures, required user decisions), rate-limit it, and clear it once handled.

## 8. Complete Swing Example: Icon, Percentage, Badge, and Attention

The following example builds a **TaskbarDemo** window. Buttons test displaying progress, adding/clearing a badge, and requesting attention; every native call checks `Taskbar.Feature`. When unsupported, the user still sees status inside the window.

The example generates its icon in memory so no external image files are needed. When run in a `headless` CI environment, it prints SKIP instead of creating a GUI. With `--self-test`, it tests the percentage calculation without needing a desktop.

Create **`TaskbarDemo.java`**, saved as UTF-8:

```java
import java.awt.BorderLayout;
import java.awt.Color;
import java.awt.FlowLayout;
import java.awt.Font;
import java.awt.Graphics2D;
import java.awt.GraphicsEnvironment;
import java.awt.Taskbar;
import java.awt.image.BufferedImage;
import javax.swing.JButton;
import javax.swing.JFrame;
import javax.swing.JLabel;
import javax.swing.JPanel;
import javax.swing.JProgressBar;
import javax.swing.SwingUtilities;

public final class TaskbarDemo {
    private final JFrame frame = new JFrame("Taskbar Java 9+");
    private final JProgressBar progress = new JProgressBar(0, 100);
    private final JLabel status = new JLabel("Ready");
    private final Taskbar taskbar;
    private int currentPercent;

    private TaskbarDemo(Taskbar taskbar) {
        this.taskbar = taskbar;
    }

    static int percent(long finished, long total) {
        if (total <= 0) return -1;
        if (finished <= 0) return 0;
        if (finished >= total) return 100;
        return (int) Math.round(100.0 * finished / total);
    }

    private boolean supports(Taskbar.Feature feature) {
        return taskbar != null && taskbar.isSupported(feature);
    }

    private static BufferedImage makeIcon() {
        BufferedImage image = new BufferedImage(
                64, 64, BufferedImage.TYPE_INT_ARGB);
        Graphics2D g = image.createGraphics();
        try {
            g.setColor(new Color(0x21609C));
            g.fillRoundRect(0, 0, 64, 64, 16, 16);
            g.setColor(Color.WHITE);
            g.setFont(new Font(Font.SANS_SERIF, Font.BOLD, 38));
            g.drawString("J", 21, 45);
        } finally {
            g.dispose();
        }
        return image;
    }

    private void addButton(JPanel panel, String text, Runnable action) {
        JButton button = new JButton(text);
        button.addActionListener(event -> action.run());
        panel.add(button);
    }

    private void show() {
        frame.setDefaultCloseOperation(JFrame.EXIT_ON_CLOSE);
        frame.setLayout(new BorderLayout(12, 12));

        BufferedImage icon = makeIcon();
        frame.setIconImage(icon);

        progress.setStringPainted(true);
        progress.setValue(0);
        progress.setString("0%");
        frame.add(progress, BorderLayout.NORTH);

        JPanel actions = new JPanel(new FlowLayout());
        addButton(actions, "+20%", () ->
                showProgress(Math.min(100, currentPercent + 20)));
        addButton(actions, "Hide progress", this::clearProgress);
        addButton(actions, "Badge 3", () -> setBadge("3"));
        addButton(actions, "Clear badge", () -> setBadge(null));
        addButton(actions, "Request attention", this::requestAttention);

        frame.add(actions, BorderLayout.CENTER);
        frame.add(status, BorderLayout.SOUTH);
        frame.pack();
        frame.setLocationRelativeTo(null);
        frame.setVisible(true);

        if (supports(Taskbar.Feature.ICON_IMAGE)) {
            try {
                taskbar.setIconImage(icon);
            } catch (UnsupportedOperationException | SecurityException ex) {
                status.setText("Cannot set Taskbar icon: " + ex.getClass().getSimpleName());
            }
        }
    }

    private void showProgress(int value) {
        currentPercent = Math.max(0, Math.min(100, value));
        progress.setValue(currentPercent);
        progress.setString(currentPercent + "%");

        try {
            if (supports(Taskbar.Feature.PROGRESS_VALUE_WINDOW)) {
                if (supports(Taskbar.Feature.PROGRESS_STATE_WINDOW)) {
                    taskbar.setWindowProgressState(frame, Taskbar.State.NORMAL);
                }
                taskbar.setWindowProgressValue(frame, currentPercent);
                status.setText("Window progress: " + currentPercent + "%");
            } else if (supports(Taskbar.Feature.PROGRESS_VALUE)) {
                taskbar.setProgressValue(currentPercent);
                status.setText("Application progress: " + currentPercent + "%");
            } else {
                status.setText("Taskbar percentage unsupported; see in-window progress bar");
            }
        } catch (UnsupportedOperationException | SecurityException ex) {
            status.setText("Using in-window progress only: "
                    + ex.getClass().getSimpleName());
        }
    }

    private void clearProgress() {
        currentPercent = 0;
        progress.setValue(0);
        progress.setString("Progress hidden");

        try {
            if (supports(Taskbar.Feature.PROGRESS_VALUE_WINDOW)) {
                taskbar.setWindowProgressValue(frame, -1);
            }
            if (supports(Taskbar.Feature.PROGRESS_STATE_WINDOW)) {
                taskbar.setWindowProgressState(frame, Taskbar.State.OFF);
            }
            if (supports(Taskbar.Feature.PROGRESS_VALUE)) {
                taskbar.setProgressValue(-1);
            }
            status.setText("Progress cleared");
        } catch (UnsupportedOperationException | SecurityException ex) {
            status.setText("Cannot clear Taskbar progress: "
                    + ex.getClass().getSimpleName());
        }
    }

    private void setBadge(String badge) {
        try {
            if (supports(Taskbar.Feature.ICON_BADGE_TEXT)
                    || supports(Taskbar.Feature.ICON_BADGE_NUMBER)) {
                taskbar.setIconBadge(badge);
                status.setText(badge == null
                        ? "Badge cleared" : "Badge: " + badge);
            } else {
                status.setText("Badge unsupported; status remains visible in app");
            }
        } catch (UnsupportedOperationException | SecurityException ex) {
            status.setText("Cannot update badge: "
                    + ex.getClass().getSimpleName());
        }
    }

    private void requestAttention() {
        try {
            if (supports(Taskbar.Feature.USER_ATTENTION_WINDOW)) {
                taskbar.requestWindowUserAttention(frame);
                status.setText("Sent window attention request");
            } else if (supports(Taskbar.Feature.USER_ATTENTION)) {
                taskbar.requestUserAttention(true, false);
                status.setText("Sent application attention request");
            } else {
                status.setText("Attention unsupported; content remains visible");
            }
        } catch (UnsupportedOperationException | SecurityException ex) {
            status.setText("Cannot request attention: "
                    + ex.getClass().getSimpleName());
        }
    }

    public static void main(String[] args) {
        if (args.length == 1 && "--self-test".equals(args[0])) {
            if (percent(0, 8) != 0 || percent(1, 8) != 13
                    || percent(8, 8) != 100 || percent(3, 0) != -1) {
                throw new AssertionError("Incorrect progress calculation");
            }
            System.out.println("PASS: progress calculation");
            return;
        }

        if (GraphicsEnvironment.isHeadless()) {
            System.out.println("SKIP: headless Taskbar demo");
            return;
        }

        SwingUtilities.invokeLater(() -> {
            Taskbar nativeTaskbar = null;
            if (Taskbar.isTaskbarSupported()) {
                try {
                    nativeTaskbar = Taskbar.getTaskbar();
                } catch (UnsupportedOperationException | SecurityException ex) {
                    System.err.println("Taskbar unavailable: "
                            + ex.getClass().getSimpleName());
                }
            }
            new TaskbarDemo(nativeTaskbar).show();
        });
    }
}
```

Compile with JDK 17 or newer:

```bash
javac --release 17 -encoding UTF-8 TaskbarDemo.java
```

Verify non-GUI logic:

```bash
java TaskbarDemo --self-test
```

Stdout:

```text
PASS: progress calculation
```

Verify headless handling explicitly:

```bash
java -Djava.awt.headless=true TaskbarDemo
```

Stdout:

```text
SKIP: headless Taskbar demo
```

On a real desktop machine, run:

```bash
java TaskbarDemo
```

A Swing window appears. Click `+20%` several times to advance progress; use `Hide progress` to clear the indicator; test `Badge 3` and `Clear badge`; switch to another app and try `Request attention` if the OS supports visual alerts. The **in-window** status bar always provides a fallback when a native feature is absent. **There is no fixed stdout** for the GUI run because interaction happens through the window and taskbar, and feature support depends on OS/provider.

### Example design notes

- `GraphicsEnvironment.isHeadless()` runs before constructing `JFrame`, so self-test and headless runs never accidentally instantiate GUI objects.
- `Taskbar.isTaskbarSupported()` checks platform capability; `isSupported(feature)` checks each operation individually.
- `SwingUtilities.invokeLater(...)` constructs and updates Swing components on the **Event Dispatch Thread (EDT)**.
- The icon is drawn onto a `BufferedImage`, assigned to `JFrame`, and also passed to Taskbar when `ICON_IMAGE` is supported.
- Progress prefers `PROGRESS_VALUE_WINDOW`, falling back to `PROGRESS_VALUE`.
- Badge `"3"` works even on platforms supporting only numeric badges; `null` clears the badge when supported.
- Attention is requested only on user button click, never fired continuously on startup.
- Each action handles `UnsupportedOperationException`/`SecurityException` as a fallback trigger so core behavior stays intact.

The example deliberately **does not simulate real background work**; buttons mutate state directly on the EDT. Applications downloading or processing data must run heavy work on background threads to keep the UI responsive.

## 9. Real Progress with `SwingWorker` and the EDT

In Swing, all updates to `JProgressBar`, `JLabel`, and window state must happen on the EDT. **Never** run file copies, network requests, or heavy computation on the EDT: the window will freeze, progress/icon updates stall, and attention requests are delayed.

Typical pattern:

```java
// Illustrative snippet inside a method running on the EDT.
// taskbarDemo is the app's UI component (encapsulating Taskbar updates).
SwingWorker<Void, Void> worker = new SwingWorker<>() {
    @Override
    protected Void doInBackground() throws Exception {
        for (int i = 0; i <= 100; i += 10) {
            // Replace with real units of work; never sleep on the EDT.
            setProgress(i); // Fires bound property "progress" to UI.
        }
        return null;
    }

    @Override
    protected void done() {
        // Back on the EDT; check results, display error or success.
    }
};
worker.addPropertyChangeListener(event -> {
    if ("progress".equals(event.getPropertyName())) {
        int value = (Integer) event.getNewValue();
        // Update JProgressBar and Taskbar here on the EDT.
    }
});
worker.execute();
```

This is an **illustrative snippet** requiring `javax.swing.SwingWorker` and integration with the app's UI components; it is not standalone. Never use a fixed `i += 10` loop as real progress: report completed units vs. total units, or indeterminate state when the total is unknown. `SwingWorker` dispatches `setProgress` property changes on the EDT.

When work finishes, always update the UI for the actual outcome: success, cancellation, or error. On error, users still need readable text and a recovery action inside the window; red or flashing taskbar indicators alone convey insufficient information.

## 10. Proper Platform Fallbacks

**Windows:** typically represents windows on the taskbar; depending on OS version, app packaging, and JDK, progress and attention behavior can vary. Check window-level progress features independently. When an app opens multiple grouped windows, the OS decides how representations combine.

**macOS:** the Dock typically represents the application; badges, attention, and icons commonly exist at the application level. Clearing attention may be handled by the OS when the user activates the app. Do not assume `setWindowProgressValue` works just because `setIconImage` works.

**Linux:** depends on desktop environment, window manager, launcher, and JDK integration with the shell. Do not conclude all Linux desktops behave identically. Java 17 Javadoc mentions limitations for certain Unity environments on Linux; in modern runtimes, check actual capabilities rather than hardcoding "Linux always has/lacks X." Launching from a terminal does not necessarily give the app the same icon behavior as launching via a `.desktop` entry.

**Headless/CI:** there is no taskbar to observe. Test business logic and verify the app does not crash without a GUI. Native interactions must be tested manually or via automated GUI tests on real desktop environments with display access.

`Taskbar.isSupported(feature)` returning `true` only proves **API support**, not that the visual effect will be visible: the OS may auto-hide icons, disable animations, omit non-displayable windows from the taskbar, or suppress attention when the app is active.

## 11. Distinguishing Taskbar, Notifications, and Accessibility

Four channels for conveying status to users:

| Channel | Purpose | Risk if used alone |
| --- | --- | --- |
| `JProgressBar`/in-window status | Communicate progress, errors, and full outcomes | Missed when user switches to another app |
| `Taskbar` progress | Quick glance at progress while app is in background | Platform may lack support |
| Badge | Unread item/task count or short status | Lacks cause description and recovery actions |
| Attention | Ask user to return to the application | OS may ignore it; repeating becomes annoying |

`Taskbar.requestUserAttention(...)` **does not replace** a notification system with rich text, sound, permissions, or notification history. Do not use it to request access permissions or communicate sensitive data. For accessibility, provide clear status text inside the window, meaningful progress updates, and indicators that do not rely solely on color or animation.

For example, on a sync error, display `"Unable to sync. Check your connection and try again."` inside the window, set window progress state to `ERROR` if supported, and request attention once. When the user views the error, clear or update the badge and attention state accordingly.

## 12. Testing Progress, Icons, and Attention

Do not write unit tests pretending to verify "taskbar flashed" by matching log strings: the OS controls visual presentation. Split testing into two layers:

1. **Logic unit tests:** test `percent`, state transition rules like `RUNNING -> PAUSED -> COMPLETED` or `ERROR`, conditions for requesting attention, and when badges are cleared. Use a fake taskbar updater interface to assert issued commands. Runs headless.
2. **GUI integration tests:** run the app on target Windows/macOS/Linux desktops, verify each real `Feature`, observe icon/progress/attention, test both focused and unfocused windows, and cover completion, cancellation, error, and multi-window scenarios.

Suggested test matrix:

| Case | Expectation |
| --- | --- |
| `java -Djava.awt.headless=true ...` | Safely skips GUI without throwing `HeadlessException` |
| `Taskbar.isTaskbarSupported()==false` | Core workflow succeeds; Swing UI displays status |
| `PROGRESS_VALUE_WINDOW` present | 0/25/100 rendered on window taskbar entry when permitted by OS |
| Only `PROGRESS_VALUE` present | Progress displayed at application level |
| Progress unsupported | `JProgressBar` and equivalent status text shown |
| `ICON_BADGE_NUMBER` present | Sets `"3"` and clears with `null` |
| `ICON_BADGE_TEXT` present | Text badge behaves per OS support |
| `USER_ATTENTION(_WINDOW)` present | Requested once, respecting OS and active-window state |
| Attention unsupported | UI still shows notification; app does not crash |
| Completed/cancelled | Native state cleared; no stale progress or badge |
| Multiple windows | Icon grouping behavior verified on target OS |

Record environment details (JDK version, OS, desktop environment, launcher, remote/headless mode) whenever reporting issues. Because taskbar integration is native, visual differences across operating systems **are not automatically Java bugs**; evaluate against product requirements and runtime feature support.

## 13. Common Pitfalls

| Error-prone practice | Why it is wrong | Proper practice |
| --- | --- | --- |
| Calling `Taskbar.getTaskbar()` unconditionally at startup in CI | Headless or unsupported platform | Check headless and `isTaskbarSupported()` |
| Checking `isTaskbarSupported()` then calling all APIs | Each `Feature` is supported independently | Check `isSupported(feature)` before each call |
| Calling only `JFrame.setIconImage(...)` expecting the Dock icon to change | Window icon differs from application icon | When `ICON_IMAGE` is supported, call `Taskbar.setIconImage(...)` |
| Passing `"NEW"` on numeric-badge-only platforms | `ICON_BADGE_NUMBER` is not free-form text | Pass numeric strings only, or use in-UI fallback |
| Calling `setProgressValue(-1)` to show "loading" | Values outside 0–100 hide progress | Use `State.INDETERMINATE` if supported, else an in-UI spinner |
| Calling `setWindowProgressState(...)` when only `PROGRESS_VALUE` exists | Window-level and app-level features differ | Pick the API matching available capabilities |
| Calling `requestUserAttention(...)` repeatedly | Causes annoying flashing or gets suppressed by OS | Trigger on discrete events and rate-limit |
| Expecting attention to bring app to foreground | OS never guarantees focus stealing | Display clear status in UI and respect user focus |
| Updating Swing widgets from a background thread | Violates EDT model; race conditions and glitches | Use `SwingWorker` or `SwingUtilities.invokeLater(...)` |
| Failing to clear badge/progress upon completion | Users see stale status | Clear indicators according to task lifecycle |
| Testing only on the developer machine | Feature availability varies across OS/JDK/launcher | Run an appropriate desktop and headless test matrix |

## 14. Production Implementation Checklist

- [ ] Core flow functions properly without `Taskbar` or individual `Feature` support.
- [ ] `GraphicsEnvironment.isHeadless()` and `Taskbar.isTaskbarSupported()` are checked before calling `getTaskbar()`.
- [ ] Window icon, application icon, and badges are handled distinctly with sharp launcher-consistent assets.
- [ ] Business progress maps accurately to 0–100, with an indeterminate representation when total is unknown.
- [ ] Window-level vs. application-level APIs are chosen accurately; `PROGRESS_STATE_WINDOW` is not used when unsupported.
- [ ] Completion, cancellation, and error paths explicitly clear native taskbar state.
- [ ] Attention is requested purposefully, without spamming or stealing focus.
- [ ] Swing updates run on the EDT; long-running work runs off the EDT.
- [ ] Status is communicated as clear UI text for accessibility.
- [ ] Headless unit tests cover logic, and GUI tests verify real OS/desktop/launcher combinations.
- [ ] `UnsupportedOperationException`/`SecurityException` from native calls trigger graceful UI fallbacks.

## Official Documentation

- [Java SE 17 — `java.awt.Taskbar`](https://docs.oracle.com/en/java/javase/17/docs/api/java.desktop/java/awt/Taskbar.html): icon, badge, progress, and attention APIs along with support rules.
- [Java SE 17 — `Taskbar.Feature`](https://docs.oracle.com/en/java/javase/17/docs/api/java.desktop/java/awt/Taskbar.Feature.html): feature list and corresponding methods.
- [Java SE 17 — `Taskbar.State`](https://docs.oracle.com/en/java/javase/17/docs/api/java.desktop/java/awt/Taskbar.State.html): window progress states.
- [OpenJDK JEP 272 — Platform-Specific Desktop Features](https://openjdk.org/jeps/272): rationale for introducing cross-platform desktop APIs in Java 9.
- [Java SE 17 — `GraphicsEnvironment`](https://docs.oracle.com/en/java/javase/17/docs/api/java.desktop/java/awt/GraphicsEnvironment.html): headless check.
- [Java SE 17 — `SwingWorker`](https://docs.oracle.com/en/java/javase/17/docs/api/java.desktop/javax/swing/SwingWorker.html): pattern separating background work from EDT GUI updates.

**Core takeaway:** `Taskbar` enhances desktop UX with icons, badges, progress, and attention, yet reliability depends on the OS and individual `Feature` support. Capability checks, in-window fallbacks, and lifecycle cleanup are essential for dependable Java desktop applications.
