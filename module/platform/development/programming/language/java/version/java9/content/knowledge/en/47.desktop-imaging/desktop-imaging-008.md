# Checking OS Support Before Calling Desktop and Imaging APIs (Java 9+)

## 1. The Problem: Same Java Code, Different Runtime Environments

A Java application can be deployed on Windows, macOS, Linux, virtual machines, headless servers, containers, or remote desktop sessions. Operations such as opening an image in the default viewer, launching a browser, moving a file to the trash, displaying a system tray icon, or updating taskbar progress depend directly on the **capabilities of the current desktop environment**. Simply having an API class present in the JDK **does not guarantee** the running environment supports that operation.

For example, `java.awt.Desktop` provides `open(File)` to open a file using the application associated with its extension by the OS. However, on a headless server there is no desktop session; or `Desktop.Action.OPEN` may be supported while `.png` files have no registered handler. Both cases require an alternate path.

In the Java 9+ ecosystem, several notable desktop capabilities remain widely used today: `Desktop.browseFileDirectory(...)`, `Desktop.moveToTrash(...)` (since Java 9), `Taskbar` (since Java 9), `SystemTray`, `Robot`, along with `ImageIO` and `BufferedImage` for windowless image processing. The key rule is to **check the right kind of support before calling, and still handle errors when calling**.

**Principle:** Never infer capabilities from `System.getProperty("os.name")`, such as assuming "Windows always supports X" or "Linux never supports Y." Check at runtime, because behavior also depends on the graphical session, window manager, application associations, user permissions, JDK/provider, and system policies.

## 2. Three Check Layers When Calling Desktop-Dependent APIs

```text
1. Is a graphical UI available?
   GraphicsEnvironment.isHeadless()
               |
       headless? ── Yes ──> Fallback without desktop
               |
               No
               v
2. Is the platform-level API/capability supported?
   Desktop.isDesktopSupported()
   Taskbar.isTaskbarSupported()
   SystemTray.isSupported()
               |
           No ───────────> Fallback
               |
              Yes
               v
3. Is the specific action/feature supported?
   Desktop.isSupported(action)
   Taskbar.isSupported(feature)
               |
           No ───────────> Fallback
               |
              Yes
               v
   Invoke the actual operation inside try/catch
   (can still fail due to file/URI/permission/handler)
```

### Layer 1 — Headless

`GraphicsEnvironment.isHeadless()` checks whether the environment can support a display, keyboard, and mouse. `true` signals not to perform operations requiring a desktop GUI. Notably, even a Windows or macOS machine can be placed in headless mode, and a Linux container may lack a display server. `-Djava.awt.headless=true` explicitly enables this mode.

`false` **does not prove** the machine provides every desktop service. You must still check specific APIs/actions and handle runtime errors.

### Layer 2 — Is the platform-level API available?

- `Desktop.isDesktopSupported()` before `Desktop.getDesktop()`.
- `Taskbar.isTaskbarSupported()` before `Taskbar.getTaskbar()`.
- `SystemTray.isSupported()` before `SystemTray.getSystemTray()`.
- For screen capture or mouse/keyboard automation with `Robot`, require a non-headless environment **and** construct `new Robot()` inside `try/catch`, since input control or screen capture permissions may be restricted by the OS.

### Layer 3 — Is the specific feature supported?

Having `Desktop` does not mean `PRINT`, `EDIT`, `BROWSE`, or `MOVE_TO_TRASH` all work. Query `desktop.isSupported(Desktop.Action.XXX)`. Likewise, having `Taskbar` does not mean progress, badges, or menus are supported; query `taskbar.isSupported(Taskbar.Feature.XXX)`.

Even when `isSupported(...)` returns `true`, acting on a **specific file or URI** can still fail. For example, `OPEN` may be supported while no default viewer exists for that file type. Maintain clear fallbacks and catch `IOException`, `UnsupportedOperationException`, and relevant access/argument exceptions per the API contract.

## 3. Current API Verification Matrix

| Need | Pre-call checks | Protected API | Sensible fallback |
| --- | --- | --- | --- |
| Open image file with default app | `!isHeadless()`, `Desktop.isDesktopSupported()`, `desktop.isSupported(OPEN)` | `desktop.open(file)` | Give user path/download, or display image inside the app |
| Open URL in browser | Desktop checks + `BROWSE` | `desktop.browse(uri)` | Display clickable button/link for user on client |
| Compose email in mail client | Desktop checks + `MAIL` | `desktop.mail(uri)` | Display address or `mailto:` link |
| Print file via registered app | Desktop checks + `PRINT` | `desktop.print(file)` | Generate output file and use in-app print flow |
| Open file manager and select file | Desktop checks + `BROWSE_FILE_DIR` | `desktop.browseFileDirectory(file)` | Provide file path or app's own file browser |
| Move file to Trash/Recycle Bin | Desktop checks + `MOVE_TO_TRASH`; require user confirmation | `desktop.moveToTrash(file)` | Do not silently delete if unavailable; report unsupported |
| Update taskbar/dock progress | `!isHeadless()`, `Taskbar.isTaskbarSupported()`, `taskbar.isSupported(PROGRESS_VALUE)` | `taskbar.setProgressValue(value)` | In-UI progress bar or log |
| Display tray icon | `!isHeadless()`, `SystemTray.isSupported()` | `SystemTray.getSystemTray()`, `add(trayIcon)` | In-app notification or log |
| Capture screen with Robot | `!isHeadless()`, `Robot` succeeds, verify permission and capture bounds | `robot.createScreenCapture(rect)` | Skip capture; ask user for permission or image file |
| Read/write image format | `ImageIO.getImageReadersByFormatName(format).hasNext()` and `getImageWritersByFormatName(...)` | `ImageIO.read`, `ImageIO.write` | Use an available format/codec or report error |
| Render images purely in memory | No desktop/headful needed; use `BufferedImage` + `Graphics2D` | `createGraphics()`, `draw...` | No OS fallback needed; handle I/O or memory limits when saving |

`java.desktop` is the module containing AWT/Swing and ImageIO APIs in modern Java SE JDKs. If using `module-info.java`, declare `requires java.desktop;`. When packaging a custom runtime with `jlink`, ensure that module is included in the runtime image.

## 4. Desktop: Checking General Support and Individual Actions

### 4.1. Common actions

`Desktop.Action` provides familiar actions `OPEN`, `EDIT`, `PRINT`, `BROWSE`, and `MAIL`; since Java 9, it also includes `BROWSE_FILE_DIR` and `MOVE_TO_TRASH`. Standard usage:

```java
if (!GraphicsEnvironment.isHeadless() && Desktop.isDesktopSupported()) {
    Desktop desktop = Desktop.getDesktop();
    if (desktop.isSupported(Desktop.Action.BROWSE)) {
        // Only here consider calling desktop.browse(uri) on user request.
    }
}
```

This is an **illustrative snippet** needing imports `java.awt.Desktop` and `java.awt.GraphicsEnvironment`. Checking `Desktop.isDesktopSupported()` before `getDesktop()` is necessary because `getDesktop()` can throw `HeadlessException` or `UnsupportedOperationException` in unsupported environments.

### 4.2. Even when an action is supported, calls can fail

For example, `Desktop.Action.OPEN` returning `true` is platform-level information. It **does not confirm** that `example.png` exists, is readable, or has a default viewer. `Desktop.open(...)` can throw `IOException` if no associated application can be launched. Capability support and execution success are two separate events.

Key per-action notes:

- `OPEN`: pass an existing `File`; the OS looks up the default app for that file type.
- `BROWSE`: pass a valid `URI`, ideally restricting schemes as needed (usually `https`). Never pass untrusted URI strings to arbitrary OS handlers.
- `MAIL`: the machine must have a default mail client supporting `mailto:`; many servers do not.
- `EDIT`/`PRINT`: depends on associations and target applications, not guaranteed to edit or print every format.
- `BROWSE_FILE_DIR`: `Desktop.browseFileDirectory(file)` locates **the parent folder and highlights the file**; both the file and parent directory must exist.
- `MOVE_TO_TRASH`: `Desktop.moveToTrash(file)` returns a `boolean` indicating whether the operation succeeded. Since this affects user data, invoke it only on explicit user action/confirmation after verifying the exact file.

### 4.3. Example of a capability-aware helper for opening images

The code below is a **method to place inside an application class**, not a standalone program. It should be called only when the user invokes **Open Image** or an authorized action to launch an external viewer:

```java
import java.awt.Desktop;
import java.awt.GraphicsEnvironment;
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean tryOpenImage(Path imagePath) {
    if (!Files.isRegularFile(imagePath)) {
        return false;
    }
    if (GraphicsEnvironment.isHeadless() || !Desktop.isDesktopSupported()) {
        return false;
    }

    try {
        Desktop desktop = Desktop.getDesktop();
        if (!desktop.isSupported(Desktop.Action.OPEN)) {
            return false;
        }
        desktop.open(imagePath.toFile());
        return true; // Asked the OS to open; does not guarantee viewer stayed visible.
    } catch (IOException | IllegalArgumentException
             | UnsupportedOperationException | SecurityException ex) {
        // Real apps should log appropriately without leaking sensitive paths.
        return false;
    }
}
```

**Helper limitations:** `return true` indicates only that Java successfully submitted the open request, not that the external viewer actually rendered the image. Conditions can also change between check and call, so `try/catch` remains essential. In a web service, `desktop.open(...)` launches on **the machine running the JVM**, not on the remote browser user's computer. For web apps, return the image or valid URL to the client browser.

## 5. Complete Java 17+ Program Checking Support Without Risky GUI Calls

The `DesktopCapabilityCheck` program prints runtime support for `Desktop`, representative actions, `Taskbar`, `SystemTray`, and registered PNG codecs. It also generates a 16 × 16 PNG using `BufferedImage` to prove **image generation requires no desktop**. The program **never opens a window, prints a file, or moves anything to the trash**.

Save as **`DesktopCapabilityCheck.java`**:

```java
import java.awt.Color;
import java.awt.Desktop;
import java.awt.Graphics2D;
import java.awt.GraphicsEnvironment;
import java.awt.SystemTray;
import java.awt.Taskbar;
import java.awt.image.BufferedImage;
import java.io.IOException;
import java.nio.file.Path;
import javax.imageio.ImageIO;

public final class DesktopCapabilityCheck {
    public static void main(String[] args) throws IOException {
        boolean headless = GraphicsEnvironment.isHeadless();
        System.out.println("Headless: " + headless);

        boolean desktopAvailable = !headless && Desktop.isDesktopSupported();
        System.out.println("Desktop available: " + desktopAvailable);
        if (desktopAvailable) {
            Desktop desktop = Desktop.getDesktop();
            for (Desktop.Action action : new Desktop.Action[] {
                    Desktop.Action.BROWSE,
                    Desktop.Action.OPEN,
                    Desktop.Action.EDIT,
                    Desktop.Action.PRINT,
                    Desktop.Action.MAIL,
                    Desktop.Action.BROWSE_FILE_DIR,
                    Desktop.Action.MOVE_TO_TRASH
            }) {
                System.out.println("Desktop." + action
                        + ": " + desktop.isSupported(action));
            }
        }

        boolean taskbarAvailable = !headless && Taskbar.isTaskbarSupported();
        System.out.println("Taskbar available: " + taskbarAvailable);
        if (taskbarAvailable) {
            Taskbar taskbar = Taskbar.getTaskbar();
            System.out.println("Taskbar progress supported: "
                    + taskbar.isSupported(Taskbar.Feature.PROGRESS_VALUE));
        }

        boolean trayAvailable = !headless && SystemTray.isSupported();
        System.out.println("System tray available: " + trayAvailable);

        boolean pngReader = ImageIO.getImageReadersByFormatName("png").hasNext();
        boolean pngWriter = ImageIO.getImageWritersByFormatName("png").hasNext();
        System.out.println("PNG reader: " + pngReader);
        System.out.println("PNG writer: " + pngWriter);

        if (pngWriter) {
            BufferedImage image = new BufferedImage(
                    16, 16, BufferedImage.TYPE_INT_ARGB);
            Graphics2D g = image.createGraphics();
            try {
                g.setColor(Color.BLUE);
                g.fillRect(0, 0, 16, 16);
            } finally {
                g.dispose();
            }
            if (!ImageIO.write(image, "png", Path.of("sample.png").toFile())) {
                throw new IOException("No PNG writer accepted the image");
            }
            System.out.println("PNG saved: sample.png");
        }
    }
}
```

### Running to reproduce a headless environment

```bash
javac -encoding UTF-8 DesktopCapabilityCheck.java
java "-Djava.awt.headless=true" DesktopCapabilityCheck
```

On a standard JDK with bundled PNG reader/writer, stdout is:

```text
Headless: true
Desktop available: false
Taskbar available: false
System tray available: false
PNG reader: true
PNG writer: true
PNG saved: sample.png
```

The command creates `sample.png` in the current directory. This output was verified by **compiling with `javac --release 17` and running on JDK 24** in headless mode; the PNG was actually created. If an environment alters ImageIO providers and lacks a PNG writer, no file is created and `PNG writer: false` is printed; never assume every codec is present.

Run **without** `java.awt.headless=true` on a desktop machine:

```bash
java DesktopCapabilityCheck
```

`Headless`, `Desktop available`, individual actions, and Taskbar/SystemTray **are not fixed**. You may see `Desktop available: true` alongside `Desktop.MOVE_TO_TRASH: false`, which is completely normal. A desktop environment does not imply every feature is supported.

### Why is the check order in the code right?

1. `GraphicsEnvironment.isHeadless()` prevents GUI access when no display exists.
2. `Desktop.isDesktopSupported()` is checked before `Desktop.getDesktop()`; individual `Desktop.Action` values are checked only when desktop support exists.
3. `Taskbar.isTaskbarSupported()` is checked before `Taskbar.getTaskbar()`; `PROGRESS_VALUE` support is checked separately.
4. `SystemTray.isSupported()` gates obtaining `SystemTray` and adding icons in real applications.
5. `ImageIO` queries the **codec registry**, independent of desktop availability; `BufferedImage` + `Graphics2D` can render in memory while headless.
6. After painting, `Graphics2D.dispose()` must be called; `ImageIO.write(...)` returns `boolean` indicating whether a writer matched, or throws `IOException` if writing fails.

This program is a **capability report**, not a guarantee that concrete GUI operations will succeed: before browsing, printing, or adding a tray icon, execution code must validate inputs and catch errors.

## 6. Taskbar and SystemTray: Two Levels of Support Checks

### 6.1. `Taskbar` (Java 9+)

`java.awt.Taskbar` enables integrating with the taskbar/dock for application icons, badges, menus, or progress **depending on platform capabilities**. Usage:

```java
if (!GraphicsEnvironment.isHeadless() && Taskbar.isTaskbarSupported()) {
    Taskbar taskbar = Taskbar.getTaskbar();
    if (taskbar.isSupported(Taskbar.Feature.PROGRESS_VALUE)) {
        taskbar.setProgressValue(40); // Value 0..100 for a task with progress.
    }
}
```

This is an **illustrative snippet** requiring imports `java.awt.Taskbar` and `java.awt.GraphicsEnvironment`. Do not hardcode progress values in a real app: compute the percentage from the task and update only if the feature is supported. `Taskbar.isTaskbarSupported()==true` **does not guarantee** `PROGRESS_VALUE`. On some desktop environments, Taskbar is completely unavailable. When unsupported, display progress inside the application window, web UI, or logs.

Other features such as `PROGRESS_VALUE_WINDOW`, `ICON_BADGE_TEXT`, `MENU`, or user attention requests must also be checked individually with `isSupported(feature)` before calling their methods. Some window-specific calls also require the window to be visible/displayable.

### 6.2. `SystemTray`

`SystemTray.isSupported()` checks access to the system tray, yet **does not guarantee all menu, icon, and event behaviors** match across platforms. If supported, construct `TrayIcon` and add it to the tray; `SystemTray.add(...)` can throw `AWTException` (e.g., space or environment limits).

```java
if (!GraphicsEnvironment.isHeadless() && SystemTray.isSupported()) {
    SystemTray tray = SystemTray.getSystemTray();
    // Create a TrayIcon with image and listeners, then call tray.add(icon).
    // On app exit: tray.remove(icon).
}
```

The snippet above is **illustrative**, not standalone; import `SystemTray` and `GraphicsEnvironment`. When providing a tray icon, offer an alternative UI path if the user cannot see the icon. Do not place critical functionality exclusively in the system tray because some environments hide or omit it.

## 7. Robot and Screenshots: Checking Real Permissions

`java.awt.Robot` can capture screenshots via `createScreenCapture(Rectangle)` or inject keyboard/mouse events. It is a low-level desktop API depending on both **a graphical session and OS permissions**. `!GraphicsEnvironment.isHeadless()` is necessary but **not sufficient**: the OS may block screen access or input control. `new Robot()` can throw `AWTException` if control privileges are not granted.

The illustrative snippet below **does not run on its own**; execute it only when the user has granted screen capture permission and the feature is explicitly needed:

```java
if (!GraphicsEnvironment.isHeadless()) {
    try {
        Robot robot = new Robot();
        Rectangle bounds = GraphicsEnvironment
                .getLocalGraphicsEnvironment()
                .getDefaultScreenDevice()
                .getDefaultConfiguration()
                .getBounds();
        BufferedImage capture = robot.createScreenCapture(bounds);
        // Save or process capture per user permission and request.
    } catch (AWTException | SecurityException ex) {
        // May be due to missing permission, display, or input-control extension.
    }
}
```

Required imports: `java.awt.Robot`, `java.awt.Rectangle`, `java.awt.AWTException`, `java.awt.GraphicsEnvironment`, and `java.awt.image.BufferedImage`. With multiple monitors, DPI scaling, or differing window managers, handle `Rectangle` and coordinate systems carefully; never assume the primary screen starts at `(0,0)` or that every window can be captured.

Screen capture is different from **in-memory bitmap processing**: creating a `BufferedImage`, color conversion, cropping, resizing, and PNG encoding require no screen capture permissions. For server-side thumbnails, charts, or image generation, use the headless imaging path.

## 8. Image Processing: Checking Codecs Rather Than OS Names

`javax.imageio.ImageIO` read/write capabilities depend on the `ImageReader`/`ImageWriter` implementations registered by providers. This is a **codec** check, not a desktop check:

```java
boolean canReadWebp =
        ImageIO.getImageReadersByFormatName("webp").hasNext();
boolean canWritePng =
        ImageIO.getImageWritersByFormatName("png").hasNext();
```

This illustrative snippet requires `javax.imageio.ImageIO`. Getting `false` for a format does not mean the OS cannot open that format in another app; it means only that **the ImageIO providers in the current JVM** advertise no support for that format name. For instance, the OS browser's codecs and ImageIO codecs are separate ecosystems. Optional codecs can be added via ImageIO service providers; never assume the JDK natively supports every modern image format.

### Reading images requires validating actual contents

```java
BufferedImage image = ImageIO.read(Path.of("input.png").toFile());
if (image == null) {
    throw new IOException("No ImageReader supports this image data");
}
System.out.println(image.getWidth() + "x" + image.getHeight());
```

This illustrative snippet needs `java.awt.image.BufferedImage`, `java.nio.file.Path`, `javax.imageio.ImageIO`, and `java.io.IOException`. `ImageIO.read` returns `null` if no matching reader is found; it can also throw `IOException` if the file is unreadable or corrupt. Limit file size, pixel counts, and resources when decoding user-uploaded files to prevent excessive memory use.

### Creating images without a window

`BufferedImage` lives in memory; `Graphics2D` renders onto it without requiring a window manager. The demo in section 5 proves `java.awt.headless=true` still creates `sample.png`. Therefore, **do not wrap all image processing in `if (!isHeadless())`**; guard only operations that display UI or interact with the desktop screen.

### Multi-resolution images and HiDPI (Java 9+)

`MultiResolutionImage` and `BaseMultiResolutionImage` provide multiple sized variants of an image so the UI can pick the right one on displays with different pixel densities. Available since Java 9, this API remains useful in Swing/AWT today. Avoid writing OS branches like "Windows uses 2x, macOS uses 3x": provide size variants if icons need HiDPI sharpness and let the rendering pipeline pick the right variant.

**Illustrative snippet** given two images `Image icon16` and `Image icon32`:

```java
Image multiSizeIcon = new BaseMultiResolutionImage(icon16, icon32);
```

Import `java.awt.Image` and `java.awt.image.BaseMultiResolutionImage`. The two images should have matching proportions and be ordered from smallest to largest. This is an image-content capability and does not replace `Desktop.isSupported` or `Taskbar.isSupported` when integrating with the OS shell.

## 9. Designing Fallbacks and Where to Perform Checks

A desktop application can prioritize behavior as follows:

1. The user requests an action, e.g., **View Image**, **Print**, or **Open Containing Folder**.
2. The application validates inputs (valid file/URI, permissions), then checks `isHeadless`, API support, and action support.
3. If supported, invoke the API **inside `try/catch`**, handling failures when the OS finds no associated app or cannot execute.
4. Otherwise, fall back appropriately: display the image inside the Swing UI, offer a download/path, or report that the feature is unavailable. Never run arbitrary OS shell commands as an uncontrolled workaround.
5. For data-mutating actions like `moveToTrash` or printing, trigger them only from explicit user requests and report status based on actual API return values.

**Do not check once and trust forever:** users can change default apps, remote desktop sessions can disconnect/reconnect, and system permissions or plugins can change mid-session. You may cache capability checks to enable UI controls, but validate current conditions and catch exceptions when invoked.

**Which machine executes the action?** `Desktop.open`, `Desktop.browse`, `Taskbar`, and `SystemTray` execute on **the machine hosting the JVM process**. If Java runs inside a web backend or cloud container, these APIs cannot open browsers or interact with a remote user's desktop. In client/server architectures, the backend should generate images/URLs or return responses to the client; the frontend handles user events with browser APIs.

**Safety:** For `Desktop.browse` and `open`, verify URIs/files come from trusted sources—never pass arbitrary schemes or unvalidated user-concatenated paths. For `Robot`, screen/mouse/keyboard access must respect actual user permissions. Do not wire desktop APIs into automated server jobs whose business logic only processes data.

## 10. Common Errors and Diagnostics

| Symptom | Common cause | Resolution |
| --- | --- | --- |
| `HeadlessException` calling `Desktop.getDesktop()` or GUI APIs | JVM is headless, lacks display, or headless flag is set | Check `GraphicsEnvironment.isHeadless()` early and provide fallbacks |
| `UnsupportedOperationException` calling a Desktop action | OS or window manager does not provide the action | Check `Desktop.isDesktopSupported()` and `Desktop.isSupported(action)` first |
| `desktop.isSupported(OPEN)==true` yet `desktop.open(file)` fails | File missing, no associated app, or external app failed to launch | Verify `Files.isRegularFile`, catch `IOException`, display path/image in-app |
| `BROWSE_FILE_DIR` unavailable or fails to select file | File manager unsupported or file/parent folder missing | Check action support and input path; fall back to showing path |
| `moveToTrash(file)` returns `false` | Move to trash failed even though action may be supported | Leave file untouched, notify user, do not permanently delete automatically |
| `Taskbar.isTaskbarSupported()==true` but setting progress fails | `Taskbar.Feature.PROGRESS_VALUE` is unsupported | Check `taskbar.isSupported(PROGRESS_VALUE)` and keep UI fallback |
| `SystemTray.isSupported()==true` but adding icon fails | Tray constraints, environment limits, or restricted permissions | Catch `AWTException` and keep functionality inside UI |
| `Robot` fails with `AWTException` | OS denies low-level input/screen permission | Never try to bypass permissions; prompt user to grant access and retry |
| `ImageIO.read(...)` returns `null` | No codec recognizes the image data | Verify ImageReader by format and check data integrity; use supported codecs |
| `ImageIO.write(...)` returns `false` | No suitable ImageWriter found | Check providers via `getImageWritersByFormatName` and pick a supported format |
| Docker/CI without GUI succeeds in exporting PNG | `BufferedImage` and ImageIO work offscreen | Expected behavior; do not tie the entire imaging pipeline to desktop presence |
| Works on dev machine, fails in production | Different JDK runtime, desktop session, OS permissions, associations, or codec SPIs | Run the capability probe directly on an equivalent production runtime and record output |

**Never use `os.name` as the primary decision source:** "Windows/Linux/macOS" are broad labels. Two machines with the same OS can support different feature sets due to window managers, session types, tool associations, or system policies.

## 11. Practical Testing Across Environments

A concise, effective testing strategy:

| Environment | What to run | Expected observation |
| --- | --- | --- |
| CI/headless | `java "-Djava.awt.headless=true" DesktopCapabilityCheck` | No GUI calls; PNG file generated when codec exists |
| Desktop Windows/macOS/Linux | `java DesktopCapabilityCheck` | Logs actual desktop/action/taskbar/tray support; never assume YES |
| Machine without a default app for a file type | `tryOpenImage(...)` helper on an authorized file | `false`/failure handled gracefully without breaking main workflow |
| Host requiring screen capture | `Robot` in tests with consent and proper permissions | Does not capture when permission missing; logs clear reason |
| Custom runtime image or added codecs | Run ImageIO probe in deployment environment | Required codecs are registered and process test payloads |

In unit tests, abstract capability checks behind an application interface to mock supported/unsupported branches. Desktop interactions and application-association outcomes should be tested as **conditional integration tests** on suitable hosts; headless CI tests verify fallback branches, not GUI rendering across all operating systems.

High-value test cases: non-existent file paths; valid file extensions containing corrupt bytes; unregistered codecs; missing default browser; an action reported as supported that errors at runtime; unavailable trash; running in a remote desktop session. None of these require guessing OS versions to reproduce.

## 12. Pre-Call Checklist for OS-Dependent APIs

1. Classify the task: does it require **the JVM host's desktop**, or just in-memory image processing?
2. If desktop is required: check `GraphicsEnvironment.isHeadless()` first.
3. Pick the right `isSupported` pair: `Desktop.isDesktopSupported`/`Desktop.Action`, `Taskbar.isTaskbarSupported`/`Taskbar.Feature`, or `SystemTray.isSupported`.
4. Validate `File`/`URI` inputs, user permissions, and security rules; trigger no side effects without an appropriate user/task event.
5. Call the API inside `try/catch`; distinguish **unsupported** from **supported action whose specific execution failed**.
6. Provide practical fallbacks: render inside the UI, offer file download, show the path, or state the feature is unavailable—without relying on OS-specific shell commands.
7. For background imaging: use `BufferedImage`, `Graphics2D`, and `ImageIO`, checking **codecs/plugins** rather than requiring a GUI JVM.
8. For `Robot`/screen capture: check headless, construct `Robot` inside `try/catch`, and respect OS screenshot/input permissions.
9. Test both headless and desktop branches on supported environments; re-run capability checks when deployment changes.
10. In client/server apps, perform Desktop actions on the **appropriate client**, never expecting a Java backend to open the end user's browser.

## 13. Applicable Official Java Documentation

- Oracle Java SE 25: [`Desktop`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/Desktop.html) — `isDesktopSupported`, `isSupported(Action)`, `open`, `browse`, `browseFileDirectory`, `moveToTrash`.
- Oracle Java SE 25: [`Taskbar`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/Taskbar.html) — `isTaskbarSupported` and `isSupported(Feature)`, since Java 9.
- Oracle Java SE 25: [`SystemTray`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/SystemTray.html) — tray/icon capabilities and platform limits.
- Oracle Java SE 25: [`GraphicsEnvironment`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/GraphicsEnvironment.html) — `isHeadless` and display-dependent operations.
- Oracle Java SE 25: [`Robot`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/Robot.html) — input-control and screen-capture permissions and limits.
- Oracle Java SE 26: [`ImageIO`](https://docs.oracle.com/en/java/javase/26/docs/api/java.desktop/javax/imageio/ImageIO.html) — reader/writer discovery, `read`, `write`.
- Oracle Java SE 25: [`BaseMultiResolutionImage`](https://docs.oracle.com/en/java/javase/25/docs/api/java.desktop/java/awt/image/BaseMultiResolutionImage.html) — HiDPI variants, a Java 9 feature still widely applicable.
