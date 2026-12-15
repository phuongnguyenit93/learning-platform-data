# Desktop: File Open, URI, and Quit Events in Java

## 1. Context and Objectives

A Java desktop application often receives requests from the **operating system** rather than solely from buttons inside its window: a user double-clicks a document associated with the app, clicks a custom URI link (deep link), or chooses **Quit** from the system menu. These requests need to be routed to the proper application logic without losing unsaved documents.

Since **Java 9**, the `java.desktop` module has provided application event handler interfaces in the **`java.awt.desktop`** package via **`java.awt.Desktop`**. This is the standard Java SE API still supported in modern JDKs, replacing vendor- or OS-specific legacy APIs for the same events.

Three scenarios covered in this lesson:

1. **File open:** the OS asks *our application* to open one or more files → `Desktop.setOpenFileHandler(...)` receives `OpenFilesEvent`.
2. **URI open:** the OS dispatches a URI to *our application* → `Desktop.setOpenURIHandler(...)` receives `OpenURIEvent`.
3. **Quit request:** the OS wants the application to exit → `Desktop.setQuitHandler(...)` receives `QuitEvent` along with a `QuitResponse` to approve or cancel the exit.

**Important prerequisite:** these events arrive only when **the OS and the app packaging/registration actually support them**. Calling `setOpenFileHandler` does not automatically register file extensions for the user; calling `setOpenURIHandler` does not automatically register a URI scheme with the OS; running via `java MainClass` also does not guarantee the OS Quit menu routes into your handler. Always check feature availability and test on a properly packaged application.

### Overall flow

```text
[File Manager / Browser / OS application menu]
          |
          |  file association / URI association / native quit request
          v
[OS dispatches event to the registered application]
          |
          v
[java.awt.Desktop + java.awt.desktop handlers]
          |
          +-- OpenFilesEvent  --> validate File list --> open matching documents
          +-- OpenURIEvent    --> validate scheme/route --> handle deep link
          +-- QuitEvent       --> check unsaved data --> QuitResponse
          |
          v
[UI on the Event Dispatch Thread + application logic]
```

Native event, UI, and I/O threads have different requirements: dispatch Swing UI updates to the **Event Dispatch Thread (EDT)**; if reading large files or accessing the network, perform heavy work off the EDT and update the UI only once results are ready.

## 2. Current APIs and Event Data

| Requirement | Support check | Registration | Handler, event, and payload |
| --- | --- | --- | --- |
| Receive file open requests | `Desktop.Action.APP_OPEN_FILE` | `desktop.setOpenFileHandler(handler)` | `OpenFilesHandler.openFiles(OpenFilesEvent)`; `event.getFiles()` is `List<File>`, `event.getSearchTerm()` may be present depending on OS |
| Receive URI open requests | `Desktop.Action.APP_OPEN_URI` | `desktop.setOpenURIHandler(handler)` | `OpenURIHandler.openURI(OpenURIEvent)`; `event.getURI()` returns `java.net.URI` |
| Receive quit requests | `Desktop.Action.APP_QUIT_HANDLER` | `desktop.setQuitHandler(handler)` | `QuitHandler.handleQuitRequestWith(QuitEvent, QuitResponse)`; invoke exactly one decision: `performQuit()` or `cancelQuit()` |
| Configure default exit behavior | Environment's `Desktop` behavior | `desktop.setQuitStrategy(strategy)` | `QuitStrategy.NORMAL_EXIT` (calls `System.exit(0)`) or `QuitStrategy.CLOSE_ALL_WINDOWS` |
| Listen for foreground, hide, sleep… | Listener/platform dependent | `desktop.addAppEventListener(listener)` | `SystemEventListener` and specialized subtypes; **does not replace** the three handlers above |

### Distinguishing "outbound" actions from "inbound from OS"

This is a very common confusion because both use `Desktop`:

| Java call | Direction | Function |
| --- | --- | --- |
| `desktop.open(file)` | **Java app → OS** | Asks the OS to open a file using its associated program |
| `desktop.browse(uri)` | **Java app → OS** | Asks the OS to open a URI using the associated browser/app |
| `desktop.setOpenFileHandler(...)` | **OS → Java app** | Receives events asking **the current app** to open files |
| `desktop.setOpenURIHandler(...)` | **OS → Java app** | Receives URIs forwarded by the OS **to the current app** |
| `desktop.setQuitHandler(...)` | **OS → Java app** | Gives the app a chance to handle an OS quit request |

`Desktop.Action.OPEN` and `Desktop.Action.BROWSE` are **different** from `Desktop.Action.APP_OPEN_FILE`/`APP_OPEN_URI`. Checking `isSupported(OPEN)` does not prove the OS supports the app's file-open handler.

### Distinguishing events and methods

- `OpenFilesEvent.getFiles()` may contain **multiple files in a single event**, so handle the whole list rather than taking only the first element and ignoring the rest when the app should open all items.
- `OpenFilesEvent.getSearchTerm()` can return search context from the OS (e.g., opening a file from system search), though an application must not assume it is always present.
- `OpenURIEvent.getURI()` returns a URI object, possibly a deep link forwarded by the system. That is **external input**; validate scheme, host, path, permissions, and parameters before acting on it.
- `QuitEvent` signals a quit request. The final decision is made through **`QuitResponse`**, not via the return value of `handleQuitRequestWith`, which returns `void`.

## 3. Checking Support and Registering at the Right Time

A desktop application should follow this order:

1. Check for a GUI environment with `GraphicsEnvironment.isHeadless()` before creating Swing/AWT components.
2. Check `Desktop.isDesktopSupported()` **before** `Desktop.getDesktop()`.
3. Obtain the `Desktop` instance, then check each `desktop.isSupported(Desktop.Action.APP_...)`. Having the API in the JDK does not guarantee the action works on the OS.
4. Register handlers **as early as possible during initialization**, before considering the app ready to receive documents and before user interaction begins.
5. Translate event payloads into application commands; avoid performing file/network I/O or slow dialogs directly inside native callbacks.
6. Provide equivalent paths for environments **lacking native event support**, such as a File → Open menu, an open button, command-line arguments, or a `WindowListener` on windows.

Basic configuration check snippet (this is **illustrative code**; add imports and enclosing class):

```java
if (!GraphicsEnvironment.isHeadless() && Desktop.isDesktopSupported()) {
    Desktop desktop = Desktop.getDesktop();

    if (desktop.isSupported(Desktop.Action.APP_OPEN_FILE)) {
        desktop.setOpenFileHandler(event ->
            System.out.println("File count: " + event.getFiles().size())
        );
    }
    if (desktop.isSupported(Desktop.Action.APP_OPEN_URI)) {
        desktop.setOpenURIHandler(event ->
            System.out.println("URI: " + event.getURI())
        );
    }
    if (desktop.isSupported(Desktop.Action.APP_QUIT_HANDLER)) {
        desktop.setQuitHandler((event, response) -> {
            // Only allow quitting once necessary work is complete.
            response.performQuit();
        });
    }
}
```

This snippet helps identify the API, though **always** calling `performQuit()` suits only applications with no unsaved state. A real editor should prompt the user, save state, and support a `cancelQuit()` branch.

### Do not "patch over" missing support by catching and ignoring arbitrarily

An action can be unsupported and cause `set...Handler` to throw `UnsupportedOperationException`; checking each action beforehand is the primary guard. You can log diagnostics if platform availability changes between check and registration. However, do not hardcode checks against an OS name and skip `isSupported(...)`, because native event support also depends on runtime, desktop session, and packaging.

## 4. Standalone Java 17+ Example: Receiving Files, Deep Links, and Native Quit

The program **`DesktopEventsDemo.java`** opens a Swing window that logs events and provides three buttons:

- **Test Open 2 Files:** invokes the file-list handler method directly so you can test application behavior **even when the OS does not support native open-file**.
- **Test URI:** feeds `learnapp://lesson/start` into the URI handler method, verifying only allowlisted routes are accepted.
- **Close Window:** closes the window normally. This button is a Swing action, **not a simulation of a native `QuitEvent`**. Native Quit can only be tested via the OS Quit menu/action when the action and packaging support it.

This practice app **only displays file paths** without reading or executing file contents, keeping focus on the event mechanism and avoiding conflating file association with automatic permission to read arbitrary files.

**File `DesktopEventsDemo.java`:**

```java
import java.awt.BorderLayout;
import java.awt.Desktop;
import java.awt.GraphicsEnvironment;
import java.io.File;
import java.net.URI;
import java.util.List;
import java.util.concurrent.atomic.AtomicBoolean;
import javax.swing.JButton;
import javax.swing.JFrame;
import javax.swing.JOptionPane;
import javax.swing.JPanel;
import javax.swing.JScrollPane;
import javax.swing.JTextArea;
import javax.swing.SwingUtilities;
import javax.swing.WindowConstants;
import java.awt.desktop.QuitResponse;

public final class DesktopEventsDemo {
    private final JFrame frame = new JFrame("Java Desktop Events");
    private final JTextArea log = new JTextArea(15, 68);
    private final AtomicBoolean nativeQuitPending = new AtomicBoolean(false);

    public static void main(String[] args) {
        if (GraphicsEnvironment.isHeadless()) {
            System.err.println("A graphical environment is required to run the Swing example.");
            return;
        }
        SwingUtilities.invokeLater(() -> new DesktopEventsDemo().start());
    }

    private void start() {
        log.setEditable(false);
        log.setLineWrap(true);
        log.setWrapStyleWord(true);

        JPanel controls = new JPanel();

        JButton testFiles = new JButton("Test Open 2 Files");
        testFiles.addActionListener(e -> acceptFiles(List.of(
            new File("example-a.txt"),
            new File("example-b.txt")
        )));
        controls.add(testFiles);

        JButton testUri = new JButton("Test URI");
        testUri.addActionListener(e ->
            acceptUri(URI.create("learnapp://lesson/start"))
        );
        controls.add(testUri);

        JButton close = new JButton("Close Window");
        close.addActionListener(e -> frame.dispose());
        controls.add(close);

        frame.setDefaultCloseOperation(WindowConstants.DISPOSE_ON_CLOSE);
        frame.add(new JScrollPane(log), BorderLayout.CENTER);
        frame.add(controls, BorderLayout.SOUTH);

        // Register native handlers before displaying the window.
        registerNativeHandlers();

        frame.pack();
        frame.setLocationRelativeTo(null);
        frame.setVisible(true);
    }

    private void registerNativeHandlers() {
        if (!Desktop.isDesktopSupported()) {
            addLine("Desktop API is unavailable in this environment.");
            return;
        }
        Desktop desktop = Desktop.getDesktop();

        if (desktop.isSupported(Desktop.Action.APP_OPEN_FILE)) {
            desktop.setOpenFileHandler(event -> {
                // Capture data from the event before switching to the EDT.
                List<File> files = List.copyOf(event.getFiles());
                SwingUtilities.invokeLater(() -> acceptFiles(files));
            });
            addLine("Receiving open-file requests is supported.");
        } else {
            addLine("OS/JDK does not support APP_OPEN_FILE.");
        }

        if (desktop.isSupported(Desktop.Action.APP_OPEN_URI)) {
            desktop.setOpenURIHandler(event -> {
                URI uri = event.getURI();
                SwingUtilities.invokeLater(() -> acceptUri(uri));
            });
            addLine("Receiving URIs from the OS is supported.");
        } else {
            addLine("OS/JDK does not support APP_OPEN_URI.");
        }

        if (desktop.isSupported(Desktop.Action.APP_QUIT_HANDLER)) {
            desktop.setQuitHandler((event, response) -> {
                // Native Quit may be requested multiple times before a reply is sent.
                if (!nativeQuitPending.compareAndSet(false, true)) {
                    return;
                }
                SwingUtilities.invokeLater(
                    () -> decideNativeQuit(response)
                );
            });
            addLine("Handling OS Quit requests is supported.");
        } else {
            addLine("OS/JDK does not support APP_QUIT_HANDLER.");
        }
    }

    private void acceptFiles(List<File> files) {
        addLine("Requested to open " + files.size() + " files:");
        for (File file : files) {
            // The demo only logs paths without opening unintended content.
            addLine("  " + file.toPath().toAbsolutePath().normalize());
        }
    }

    private void acceptUri(URI uri) {
        boolean allowed = "learnapp".equalsIgnoreCase(uri.getScheme())
            && "lesson".equalsIgnoreCase(uri.getHost())
            && "/start".equals(uri.getPath())
            && uri.getRawQuery() == null
            && uri.getRawFragment() == null;

        if (allowed) {
            addLine("Valid deep link: open lesson screen /start");
        } else {
            addLine("Rejected URI outside allowed route: " + uri);
        }
    }

    private void decideNativeQuit(QuitResponse response) {
        try {
            int choice = JOptionPane.showConfirmDialog(
                frame,
                "The OS requested to quit the application. Continue?",
                "Confirm Quit",
                JOptionPane.YES_NO_OPTION
            );

            if (choice == JOptionPane.YES_OPTION) {
                response.performQuit();
            } else {
                response.cancelQuit();
                addLine("Cancelled Quit request from the OS.");
            }
        } finally {
            nativeQuitPending.set(false);
        }
    }

    private void addLine(String message) {
        // All calls to addLine() here run on the Swing EDT.
        log.append(message + System.lineSeparator());
        log.setCaretPosition(log.getDocument().getLength());
    }
}
```

In the directory containing the source file, using JDK 17 or newer:

```bash
javac -encoding UTF-8 DesktopEventsDemo.java
java DesktopEventsDemo
```

**Verifiable outcome:** a window appears. Clicking **Test Open 2 Files** logs a line with file count `2` followed by two absolute paths (the directory prefix varies by machine). Clicking **Test URI** logs exactly:

```text
Valid deep link: open lesson screen /start
```

The lines reporting `APP_OPEN_FILE`, `APP_OPEN_URI`, and `APP_QUIT_HANDLER` support depend on OS and JDK. Because this is a Swing program, **there is no fixed stdout in the terminal on a GUI machine**. In a headless environment, the example prints a graphics error message to **stderr** and exits.

### 4.1. Why does this code respect proper boundaries?

- The `setOpenFileHandler` and `setOpenURIHandler` lambdas extract the needed payload from the event and dispatch UI updates to the EDT via `SwingUtilities.invokeLater`, never assuming native callbacks always execute on the EDT.
- `acceptFiles` iterates over **all files**; in a real editor, each entry can go through "validate file type → check permissions → read file on worker thread → open tab."
- `acceptUri` accepts only a predefined **scheme + host + path + query/fragment constraint**. Receiving `getURI()` does not grant permission to fetch URLs or open arbitrary files from a path.
- `QuitResponse` is a **one-shot** response to an OS request. `performQuit()` approves it and executes the default quit strategy; `cancelQuit()` asks the OS to abort that quit attempt.
- `nativeQuitPending` prevents opening multiple dialogs for repeated Quit requests while the first decision is still pending; per the `QuitHandler` contract, repeated requests before a response are passed the same pending `QuitResponse`.
- The **Close Window** button only disposes the `JFrame`. It **does not** simulate an OS-emitted `QuitEvent`/`QuitResponse`. To protect unsaved documents when a user clicks the window close button (X), install a `WindowListener` separately and invoke the same application save-prompt workflow.

**Demonstration scope:** the example logs paths without building an editor or managing unsaved state. In an application with unsaved documents, wire `decideNativeQuit` to document dirty state and call `performQuit` only after saving succeeds or the user explicitly chooses to discard changes.

## 5. The Quit Mechanism: One-Shot Response, Cancellation, and Completion

`Desktop.setQuitHandler(...)` is not the same as `Runtime.addShutdownHook(...)`:

- **QuitHandler** represents the OS **asking** the application to exit, which can be cancelled. The user can choose to keep the app open to save documents.
- **Shutdown hooks** run in many JVM termination scenarios, yet provide no standard way to veto an OS Quit request. Never use a shutdown hook as a substitute for `QuitResponse.cancelQuit()`.
- Calling `System.exit(0)` directly from within the app can terminate the JVM **without generating a native `QuitEvent`**; do not expect `QuitHandler` to intercept every exit path automatically.

According to the `QuitHandler.handleQuitRequestWith(...)` contract:

1. The application must **call either `performQuit()` or `cancelQuit()`**, or otherwise ensure the application actually terminates.
2. If handling requires complex UI, you may retain `QuitResponse` and respond from another thread once finished, rather than blocking inside the native callback.
3. The OS may issue multiple Quit requests **before the first request is answered**; the handler may be called multiple times with the **same `QuitResponse`**.
4. Once one of the two methods has been called, that `QuitResponse` **cannot change its decision**.
5. `cancelQuit()` can **abort a pending system logout, restart, or shutdown** if the OS is asking applications to quit as part of that process. Do not refuse indiscriminately.

A quit workflow for a document-saving app typically has three branches:

| State / user choice | Proper action |
| --- | --- |
| No unsaved data | Prepare shutdown, `response.performQuit()` |
| Unsaved data, user chooses **Save** | Finish saving and verify success, then `performQuit()` |
| User chooses **Cancel**, or saving fails and user stays | `response.cancelQuit()` |
| User chooses **Don't Save & Quit** | Record explicit choice and `performQuit()` |

When `performQuit()` is called, JSSE is unrelated; this is a desktop API. Actual behavior follows `QuitStrategy`: `NORMAL_EXIT` calls `System.exit(0)`, whereas `CLOSE_ALL_WINDOWS` closes open windows. With the close-windows strategy, keep in mind that `WindowListener` instances may run; do not confuse "closing one JFrame" with "accepting an application-wide Quit command."

### Avoiding data loss on sudden OS termination

Even with a `QuitHandler` registered, the system can forcibly terminate a process due to crashes, kills, resource exhaustion, or restart policies. `Desktop.enableSuddenTermination()` further lets supported platforms terminate the app **without notifying QuitHandler or shutdown hooks**. Therefore, never enable sudden termination while unsaved state exists; implement appropriate autosave and recovery instead.

All of these mechanisms belong to **desktop GUI** lifecycle management, not stopping backend/headless services in containers.

## 6. Opening Files: Multiple Items, Formats, and Permissions

`OpenFilesEvent` is an **OS request**, not proof that file contents are safe. When replacing the demo's `acceptFiles(...)` with real document opening:

1. Convert `File` → `Path`, verify it is valid, exists, is a regular file, and is readable by the app.
2. Accept only formats the application supports; **a file extension is a hint**, not proof of contents.
3. Enforce size limits before loading files into memory; avoid blocking the EDT on large reads.
4. When reading documents that may contain macros, scripts, serialization, or external URIs, use safe parsers and enforce application content policies.
5. If an event delivers multiple files, open each requested document or report per-file errors clearly; do not silently drop the second file.
6. When files are opened by the OS during app startup, buffer requests **until all windows/tabs are ready**, such as queueing them and processing sequentially.

In Swing, use `SwingWorker` or `ExecutorService` to read files off the EDT and publish UI results back on the EDT. Never let native callbacks perform multi-second I/O synchronously.

Some platforms supply `event.getSearchTerm()` when a user opens a file from a search UI. Use it only as a highlight hint; never treat a search term as a filename, authorization, or shell-command input.

## 7. Opening URIs: Deep Links Must Be Validated

`OpenURIEvent` is useful when the OS has associated a URI with the application, such as:

```text
learnapp://lesson/start
```

However, `java.net.URI` only parses syntax; external URIs can contain arbitrary schemes, hosts, queries, fragments, or percent-encoding. To avoid unintentionally letting external callers open system paths, load malicious URLs, or trigger privileged operations:

- Use an **allowlist** for schemes, routes, and action types; never pass raw URIs directly into `Desktop.browse(uri)`, `ProcessBuilder`, or `Files.readString(Path.of(uri))` without validation.
- Verify user/origin and authorization if a deep link leads to sensitive functionality. A deep link does not carry authentication by itself; never mutate data simply because a URI carries `action=delete` or similar parameters.
- If the app handles HTTP(S) URLs, do not turn link handling into an SSRF proxy or arbitrary internal resource loader; enforce address and network policies just like any untrusted input.
- Restrict parameter length and format; do not repeatedly percent-decode and treat the result as a verified path.
- Define behavior when the app is already open, when not logged in, when the link is invalid, and when activated multiple times.

The pattern in `acceptUri` intentionally accepts only one exact route. Larger applications should use an explicit router with strict parsing/validation and unit tests covering rejected paths, queries, and URIs.

**Do not equate URI with URL:** a `URI` is a general resource identifier that can use a custom scheme; a `URL` typically implies location/retrieval mechanics and protocol handlers. Receiving `OpenURIEvent` does not mean the JDK has accessed the network or downloaded any target resource.

## 8. OS Integration and Application Packaging

### Opening files via OS file associations

On desktop operating systems, users often choose "Open With…" or double-click a file extension associated with an app. Registering associations is **the job of the OS or installer**, not `setOpenFileHandler(...)`.

With current JDKs, **`jpackage`** supports `--file-associations` to describe file types handled by the app. Example properties file:

**`association.properties`:**

```properties
extension=demo
mime-type=application/x-demo-document
description=Demo document
```

An **illustrative** command when the JAR resides in `app-input`:

```bash
jpackage --name DesktopEventsDemo --input app-input --main-jar DesktopEventsDemo.jar --file-associations association.properties
```

Real commands require choosing package type, permissions, and installation steps per OS; building and installing packages must be verified on **the actual target platform**. In the demo, the app merely logs `.demo` paths; a real editor must implement file reading itself. Using `jpackage` to create file associations does not imply that running Java directly from a terminal will receive the same native events.

**macOS particularity:** per the `Desktop.setOpenFileHandler(...)` Javadoc, file-open notifications via JDK desktop integration arrive only when the Java app is a **bundled application** with matching `CFBundleDocumentTypes` in `Info.plist`. Therefore, merely running `java DesktopEventsDemo` and seeing no callback **is not sufficient** to conclude the code is broken.

### Custom URI schemes

For `learnapp://...`, the app must be registered with the OS as handler for that scheme. On **macOS**, `Info.plist` uses `CFBundleURLTypes`/`CFBundleURLSchemes` to declare schemes. Windows and Linux have their own protocol registration mechanisms; configuring `--file-associations` for **file extensions does not replace** URI scheme registration.

Only when the OS routes the URI to the application and the Java platform supports `APP_OPEN_URI` will the handler have a chance to receive `OpenURIEvent`. Some launchers pass file paths or URIs via **command-line arguments** or spawn a second process instead of sending events to a running instance; application design must account for the single-instance vs. multi-instance model of the actual packaging.

### Quit requests from the OS menu

The macOS Quit menu or OS-initiated quit commands can trigger native events. On other platforms, `APP_QUIT_HANDLER` may be unavailable. Closing a window via X, invoking an in-app Quit command, and `System.exit(...)` are separate paths; to keep unsaved-data prompts consistent, extract the business logic into **one shared function** called from `WindowListener`, File → Exit, and the native `QuitHandler`.

## 9. Testing and QA Within Appropriate Scope

### Testing without packaging

Run `DesktopEventsDemo` from a GUI terminal:

1. The window opens without `HeadlessException`.
2. Click **Test Open 2 Files** → observe count `2` and two distinct paths.
3. Click **Test URI** → observe route `/start` accepted.
4. Click **Close Window** → the window closes.
5. Read the three action-support lines to see which native handlers **can** be registered on this runtime.

These tests **do not prove the OS delivers native events**; they verify internal handling and registration succeed without errors in the current environment.

### Testing native integration on the packaged app

| Scenario | Expected observation |
| --- | --- |
| Open an associated file from the file manager | OS routes to the app; handler receives `OpenFilesEvent` when supported by the platform |
| Open multiple files at once | `getFiles()` handles all files, or the app receives corresponding open requests per OS delivery |
| Open a registered URI scheme | `OpenURIEvent.getURI()` receives the URI; router rejects links outside the allowlist |
| Trigger file/URI open before a window exists | Registered early enough; requests are not lost while UI initializes |
| Choose Quit with no unsaved data | `performQuit()` runs and the app exits per the chosen strategy |
| Choose Cancel in the Quit dialog | `cancelQuit()` runs and the app keeps running |
| Send rapid repeated Quit requests | No duplicate dialogs open, and an already-answered `QuitResponse` is never reused |
| Test on an OS lacking action support | Internal menus/buttons still work; no crash from `UnsupportedOperationException` |

When testing native Quit flows, use a scratch test document; never trigger logout/shutdown on a live workstation merely to generate an event.

## 10. Common Pitfalls

| Symptom | Possible cause | Fix |
| --- | --- | --- |
| `Desktop.getDesktop()` throws or GUI missing | Headless/container or platform lacks Desktop API | Check `GraphicsEnvironment.isHeadless()` and `Desktop.isDesktopSupported()` first |
| `setOpenFileHandler`/`setOpenURIHandler` rejected | Action unsupported by platform/JDK | Check the **exact** `APP_OPEN_FILE`/`APP_OPEN_URI` action; provide alternate open paths |
| Handler registered, but double-clicking file triggers no callback | Missing file association, unpackaged app, launcher passes path via args | Verify installer, `Info.plist`/file associations, and OS delivery mechanism |
| Deep link fails to launch app | Scheme unregistered with OS; only Java handler was set | Configure platform URI scheme registration and test bundled app |
| Confusing `desktop.open(file)` with receiving events for current app | Inverted API direction | Distinguish outbound `open`/`browse` from inbound `setOpen...Handler` |
| App freezes when opening large files | Reading/parsing directly on the EDT or native callback | Move I/O to a worker thread and update UI on the EDT |
| App drops the second file | Only reading `getFiles().get(0)` | Iterate over the entire `List<File>` or clearly enforce a multi-file policy |
| Quit hangs or leaves OS waiting | Handler called neither `performQuit()` nor `cancelQuit()` | Ensure every request receives one decision, even on errors or cancelled saves |
| App still exits after clicking Cancel | Calling `System.exit(0)` or `frame.dispose()` in the cancel branch | Exit only after user approval and completed save |
| Native Quit doesn't trigger on clicking X | `WindowEvent` is distinct from native `QuitEvent` | Add a `WindowListener`/Exit menu sharing the unsaved-data check |
| Native Quit skipped despite registered handler | OS unsupported or sudden termination enabled | Verify action support, packaging, and sudden-termination policy |
| Unintended URIs trigger features | Missing scheme/route/auth validation | Use an allowlist and authenticate/authorize before executing logic |

## 11. Modern Design Takeaways

**An OS event handler should only be a thin adapter.** Keep layers distinct:

```text
Native/Desktop adapter:
  OpenFilesEvent / OpenURIEvent / QuitEvent
                |
                v
Application commands:
  openDocuments(files) / openDeepLink(uri) / requestQuit()
                |
                v
Validation, model, persistence, UI state
                |
                v
EDT for UI; worker thread for I/O; QuitResponse for native Quit
```

That architecture lets file/URI opening behave identically from Swing menus, command-line arguments, deep links, and native OS events. It also makes business logic testable without faking OS events.

In Java 9+, prefer standard `java.awt.desktop` and `java.awt.Desktop` on supported JDKs. Do not build new code around legacy single-OS interfaces; do not assume Swing/AWT or Desktop APIs work in headless/server environments. Future desktop integration behavior depends on the JDK version, OS, desktop session provider, and packaging mechanism, so **actual capability must always be verified on the final packaged build**.

## References

- [Java SE 25: `java.awt.Desktop`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/Desktop.html) — `isDesktopSupported`, `isSupported`, the three `set...Handler` methods, `setQuitStrategy`, and macOS constraints.
- [Java SE 25: `OpenFilesHandler`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/desktop/OpenFilesHandler.html) — file-open callback contract.
- [Java SE 25: `OpenFilesEvent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/desktop/OpenFilesEvent.html) — `getFiles`, `getSearchTerm`.
- [Java SE 25: `OpenURIEvent`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/desktop/OpenURIEvent.html) — `getURI`.
- [Java SE 25: `QuitHandler`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/desktop/QuitHandler.html) and [`QuitResponse`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/desktop/QuitResponse.html) — single response, duplicate requests, and effect of cancelling Quit.
- [Java SE 25: `QuitStrategy`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/desktop/QuitStrategy.html) — application termination strategy.
- [Oracle: jpackage, file associations support](https://docs.oracle.com/en/java/javase/23/jpackage/support-application-features.html) — registering file extensions via the packager.
- [Apple: `CFBundleURLTypes`](https://developer.apple.com/documentation/bundleresources/information-property-list/cfbundleurltypes) — registering custom URI schemes on macOS.

The examples use standard APIs available since Java 9 and still maintained; the walkthrough targets **Java 17+** for compilation in modern environments.
