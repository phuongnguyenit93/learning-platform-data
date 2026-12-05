# Redrawing, Terminal Size, and Updating View Data

Spring Shell 3.x's Terminal UI renders interfaces through TerminalUI, View, and Screen. When data changes or the terminal window is resized, the application must request a UI redraw so content and layout reflect the new state.

Three actions must be coordinated:

- **Updating the model:** storing the new state that the view will display.
- **Measuring terminal dimensions:** reading the current column and row counts to compute display bounds.
- **Requesting a redraw:** notifying the event loop to repaint the screen using the updated model and dimensions.

This lesson uses the Spring Shell 3.2.x/3.3.x Terminal UI API. Examples use TerminalUIBuilder, BoxView, Screen, and JLine Terminal.

## 1. Roles of TerminalUI, View, and Screen

TerminalUI coordinates the terminal, event loop, keyboard/mouse events, and view tree. A View is a visual element that can draw itself and contain child views. Screen is the intermediate virtual display surface between views and the low-level terminal.

| Component | Responsibility |
|---|---|
| TerminalUI | Initializes the root view, manages the event loop, focus, and redraw requests |
| TerminalUIBuilder | Creates a TerminalUI configured with required services |
| View | Represents a renderable UI region |
| BoxView | Base view that can draw a title, background, and border |
| Screen | Provides the drawing surface and Writer for rendering content |
| EventLoop | Receives and dispatches messages, key, mouse, signal, and redraw requests |
| Terminal | Provides terminal window dimensions and system signals |

Basic initialization flow:

~~~text
TerminalUIBuilder
       |
       v
TerminalUI
       |
       +---- configure(rootView)
       |
       +---- setRoot(rootView, fullScreen)
       |
       v
    run()
       |
       v
   EventLoop
       |
       v
   View.draw(Screen)
       |
       v
    Terminal
~~~

TerminalUI.run() runs the UI loop and blocks until the loop terminates. Configure views and attach the root before calling run().

## 2. Creating TerminalUI with TerminalUIBuilder

Spring Shell Boot provides an auto-configured TerminalUIBuilder. You can inject the builder via constructor:

~~~java
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.stereotype.Component;

@Component
public class DashboardScreen {

    private final TerminalUIBuilder terminalUIBuilder;

    public DashboardScreen(TerminalUIBuilder terminalUIBuilder) {
        this.terminalUIBuilder = terminalUIBuilder;
    }

    public void show() {
        TerminalUI ui = terminalUIBuilder.build();
        BoxView root = new BoxView();

        ui.configure(root);
        ui.setRoot(root, true);
        ui.run();
    }
}
~~~

build() creates a new TerminalUI and applies configuration from the builder. configure(view) attaches required services to the view, including the event loop, theme resolver, theme name, and view service.

You do not need to create an event loop or theme resolver manually when using the Spring Shell Boot-configured builder. If constructing TerminalUI manually via the Terminal constructor, the application must ensure all required services and view configurations are supplied.

## 3. Drawing Content with BoxView and Screen.Writer

BoxView is a base view capable of showing a title and border. setDrawFunction(...) accepts a callback invoked after the view has drawn its frame. The callback receives Screen and the bounding Rectangle, then returns the rectangle.

~~~java
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.shell.component.view.screen.Screen;
import org.springframework.stereotype.Component;

@Component
public class DashboardScreen {

    private final TerminalUIBuilder terminalUIBuilder;

    public DashboardScreen(TerminalUIBuilder terminalUIBuilder) {
        this.terminalUIBuilder = terminalUIBuilder;
    }

    public void show() {
        TerminalUI ui = terminalUIBuilder.build();
        BoxView root = new BoxView();
        root.setTitle("Service status");

        root.setDrawFunction((screen, rect) -> {
            Screen.Writer writer = screen.writerBuilder().build();
            writer.text("Service is running", rect.x() + 1, rect.y() + 1);
            writer.text("Press Ctrl+C to exit", rect.x() + 1, rect.y() + 2);
            return rect;
        });

        ui.configure(root);
        ui.setRoot(root, true);
        try {
            ui.run();
        }
        finally {
            ui = null;
            root.destroy();
        }
    }
}
~~~

Screen.Writer can write a string at coordinates (x, y) or align text within a Rectangle. Centering example:

~~~java
import org.springframework.shell.component.view.screen.HorizontalAlign;
import org.springframework.shell.component.view.screen.VerticalAlign;

writer.text(
        "Hello World",
        rect,
        HorizontalAlign.CENTER,
        VerticalAlign.CENTER);
~~~

Coordinates and dimensions are measured in terminal character cells. When drawing multiple lines, rely on rect.x(), rect.y(), rect.width(), and rect.height() so you never write outside the assigned bounds.

Draw callbacks should stay concise: read a data snapshot, format it, and write content. Do not call databases, HTTP endpoints, or blocking I/O inside the callback because it runs during rendering and can freeze the interface.

## 4. Requesting a Full-Screen Redraw

After data changes, call TerminalUI.redraw():

~~~java
state.set(latestState);
ui.redraw();
~~~

redraw() requests repainting the entire screen. This API posts a message into the event loop; the message is processed when the event loop is ready. Thus, redraw() is an asynchronous UI refresh request, not a synchronous call that paints immediately at that line of code.

You can also dispatch a redraw message directly via the event loop:

~~~java
import org.springframework.shell.component.message.ShellMessageBuilder;

ui.getEventLoop().dispatch(ShellMessageBuilder.ofRedraw());
~~~

This is the same message type used internally by TerminalUI.redraw(). In regular application code, calling ui.redraw() is clearer; direct dispatch is useful when already working with other event loop messages.

Never call view.draw(screen) directly to refresh the UI. TerminalUI must coordinate rendering, layers, view bounds, and the event loop; update the model and request a redraw instead.

## 5. Updating View Data After a Service Returns Results

Views should read data from a model or snapshot. When new data arrives, swap the snapshot and request a redraw. This keeps the draw callback from querying services on every render pass.

~~~java
import java.util.concurrent.atomic.AtomicReference;

import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.shell.component.view.screen.Screen;
import org.springframework.stereotype.Component;

@Component
public class DashboardScreen {

    private record DashboardState(long completed, String status) {
    }

    private final AtomicReference<DashboardState> state =
            new AtomicReference<>(new DashboardState(0, "Initializing"));

    private volatile TerminalUI ui;
    private final TerminalUIBuilder terminalUIBuilder;

    public DashboardScreen(TerminalUIBuilder terminalUIBuilder) {
        this.terminalUIBuilder = terminalUIBuilder;
    }

    public void show() {
        ui = terminalUIBuilder.build();
        BoxView root = new BoxView();
        root.setTitle("Processing progress");

        root.setDrawFunction((screen, rect) -> {
            DashboardState snapshot = state.get();
            Screen.Writer writer = screen.writerBuilder().build();

            if (rect.width() > 4 && rect.height() > 1) {
                writer.text(
                        "Processed: " + snapshot.completed(),
                        rect.x() + 1,
                        rect.y() + 1);
            }
            if (rect.width() > 4 && rect.height() > 2) {
                writer.text(
                        "Status: " + snapshot.status(),
                        rect.x() + 1,
                        rect.y() + 2);
            }
            return rect;
        });

        ui.configure(root);
        ui.setRoot(root, true);
        ui.run();
    }

    public void onProgress(long completed, String status) {
        state.set(new DashboardState(completed, status));
        TerminalUI current = ui;
        if (current != null) {
            current.redraw();
        }
    }
}
~~~

In this example, AtomicReference lets the draw callback read a consistent snapshot when data is updated from another thread. onProgress(...) updates the state and requests a redraw. When the event loop repaints, the callback reads the latest snapshot.

For applications with richer data, create an immutable view model holding only the fields needed for display. Do not pass JPA entities or complex service objects directly into draw callbacks.

## 6. Getting the Current Terminal Size

JLine Terminal.getSize() returns the dimensions of the currently displayed terminal window. Size provides:

- getColumns(): number of character cells horizontally.
- getRows(): number of rows vertically.

Example:

~~~java
import org.jline.terminal.Size;
import org.jline.terminal.Terminal;

Size size = terminal.getSize();
int columns = size.getColumns();
int rows = size.getRows();
~~~

Terminal dimensions are measured in character cells, not pixels. Do not use desktop window pixel widths to compute terminal layouts.

Read the current size whenever recalculating layout. Do not hardcode dimensions such as 80 x 24 as the user's real terminal size; they are only suitable as simulated dimensions in certain tests.

## 7. Adjusting Display Bounds to Terminal Size

TerminalUI.setRoot(view, fullScreen) specifies whether the root view requests full-screen mode. When fullScreen is true, the root view's default bounds match the terminal size. You can customize that calculation via setFullScreenViewRect(...).

Example leaving a one-cell margin on every edge:

~~~java
import org.jline.terminal.Size;
import org.springframework.shell.geom.Rectangle;

ui.setFullScreenViewRect((terminal, view) -> {
    Size size = terminal.getSize();
    int width = Math.max(1, size.getColumns() - 2);
    int height = Math.max(1, size.getRows() - 2);
    return new Rectangle(1, 1, width, height);
});
~~~

The callback receives Terminal and View, allowing it to calculate a rectangle from current dimensions rather than keeping a fixed rectangle.

For views that do not occupy the full screen, use setNonfullScreenViewRect(...):

~~~java
ui.setNonfullScreenViewRect((terminal, view) -> {
    Size size = terminal.getSize();
    int height = Math.min(8, size.getRows());
    return new Rectangle(0, 0, size.getColumns(), height);
});
ui.setRoot(root, false);
~~~

By default, the non-full-screen region uses the rectangle already assigned to the root view if that rectangle is non-empty. Otherwise, Spring Shell defaults to a region starting at (0, 0), spanning the terminal's columns and 5 rows high.

Use Math.max or Math.min when calculating dimensions so you never construct a rectangle with negative width or height when the terminal is very small.

## 8. Reacting When the User Resizes the Window

On terminals supporting resize signals, JLine provides Terminal.Signal.WINCH. The application can register a signal handler to read the new size and request a redraw:

~~~java
import org.jline.terminal.Terminal;
import org.jline.terminal.Terminal.SignalHandler;

SignalHandler previousHandler = terminal.handle(
        Terminal.Signal.WINCH,
        signal -> ui.redraw());

try {
    ui.run();
}
finally {
    terminal.handle(Terminal.Signal.WINCH, previousHandler);
}
~~~

Upon receiving WINCH, you can read terminal.getSize() to obtain the effective dimensions and call redraw(). If the rectangle is computed via setFullScreenViewRect or setNonfullScreenViewRect, the callback receives the current terminal on the next render pass and can recalculate the view bounds.

Signal support and delivery depend on the terminal, operating system, and execution environment. If the environment does not emit WINCH, you can still trigger a redraw after another layout-affecting event such as switching panels, updating content, or navigating.

Do not call Screen.resize(...) to resize the physical terminal. Screen is a virtual drawing surface; actual window dimensions are provided by JLine via Terminal.

## 9. Combining Data Updates and Size Changes

A view can experience two kinds of changes:

1. **Data changes:** metrics, task status, or updated list items.
2. **Size changes:** terminal columns or rows change.

Both can lead to ui.redraw(). Inside the draw callback, read the latest snapshot and use the current rectangle to decide how much content to display.

~~~java
root.setDrawFunction((screen, rect) -> {
    DashboardState snapshot = state.get();
    Screen.Writer writer = screen.writerBuilder().build();

    int contentWidth = Math.max(0, rect.width() - 2);
    int contentHeight = Math.max(0, rect.height() - 2);

    if (contentHeight >= 1 && contentWidth >= 12) {
        writer.text(
                shorten("Status: " + snapshot.status(), contentWidth),
                rect.x() + 1,
                rect.y() + 1);
    }
    if (contentHeight >= 2 && contentWidth >= 12) {
        writer.text(
                "Processed: " + snapshot.completed(),
                rect.x() + 1,
                rect.y() + 2);
    }
    return rect;
});
~~~

The shorten(...) helper in the example is an application utility that truncates text by display width. For Vietnamese or Unicode characters that have varying terminal cell widths, use a terminal character-width measurement API rather than relying solely on String.length().

On narrow terminals, hide secondary columns or show only essential metrics. On taller terminals, the view can display extra history or details. Layouts should adapt based on rect.width() and rect.height() to fit the actual allocated bounds.

## 10. Using EventLoop to Send Redraws

EventLoop coordinates messages across the UI lifecycle. It provides dispatch(...) to send messages, keyEvents() and mouseEvents() to receive input events, along with system and view event streams.

Two ways to request a redraw:

~~~java
// Standard approach
ui.redraw();

// Dispatch redraw message directly into the event loop
ui.getEventLoop().dispatch(ShellMessageBuilder.ofRedraw());
~~~

ShellMessageBuilder.ofRedraw() creates a redraw message. TerminalUI.redraw() already performs this dispatch, so there is no need to call both for the same update.

If a background operation generates many rapid updates, batch or throttle redraw frequency. Repainting the whole screen on every byte or every record can saturate the event loop and make keyboard/mouse interaction sluggish.

## 11. View Lifecycle and Cleanup

TerminalUI.run() is blocking. When the loop terminates, clean up any resources registered by the application:

- Restore replaced signal handlers.
- Cancel subscriptions or background tasks no longer needed.
- Call destroy() on custom views when no longer used.
- Do not close a Spring-managed Terminal if the application does not own that terminal.

Example:

~~~java
try {
    ui.run();
}
finally {
    terminal.handle(Terminal.Signal.WINCH, previousHandler);
    root.destroy();
}
~~~

If background tasks update the model, cancel those tasks or subscriptions when the UI exits so they do not keep calling redraw() on a stopped UI.

## 12. Common Issues

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Model data changed but screen looks stale | Redraw was not requested | Update the model and call ui.redraw() |
| Screen flickers or repaints excessively | Calling redraw continuously in a tight loop | Batch updates and throttle redraw frequency |
| Content is clipped on narrow terminals | View uses hardcoded coordinates or sizes | Compute layout from rect.width() and rect.height() |
| View does not expand when terminal widens | Root view uses a fixed rectangle | Use setFullScreenViewRect or setNonfullScreenViewRect based on terminal.getSize() |
| Stale artifacts remain after resize | Missing redraw or callback does not paint the full region | Dispatch redraw and ensure the callback paints complete state |
| Text overflows outside the frame | Forgot padding and rectangle bounds | Write within the inner content region of the rectangle |
| UI freezes while updating data | Draw callback invokes a service or blocking I/O | Load data outside the callback; callback only reads a snapshot |
| UI corrupts after printing logs | Writing directly to terminal writer while full-screen UI runs | Log through a logger; update notices in a view and redraw |
| Resize does not change layout | Terminal does not emit signal or handler not registered | Check WINCH, re-read Terminal.getSize(), and request redraw from appropriate events |
| Resize handler still fires after UI closes | Failed to restore the previous handler | Restore the handler inside finally |

## 13. Testing Redraws and Resizing

Test views across multiple terminal sizes and data states:

| Scenario | What to Verify |
|---|---|
| Startup on 80 x 24 terminal | Root view occupies the configured region |
| Shrink to 40 x 12 | Content stays within rectangle; secondary fields are hidden or shortened |
| Expand terminal | View utilizes additional space appropriately |
| Change data snapshot | Subsequent redraw displays updated data |
| Updates from background thread | UI redraws without querying services in the draw callback |
| Exit UI | Signal handlers and subscriptions are cleaned up |
| Terminal does not emit resize signals | Other update events can still trigger redraws |

You can unit test rectangle calculations using simulated dimensions. To verify resize signals and rendering on real terminals, run integration tests with a pseudo-terminal or test manually in a terminal emulator.

## 14. Implementation Workflow

1. Create TerminalUI using TerminalUIBuilder.
2. Create the root view, such as BoxView, and configure its draw callback.
3. Call ui.configure(view) followed by ui.setRoot(view, fullScreen).
4. If custom bounds are needed, configure setFullScreenViewRect or setNonfullScreenViewRect.
5. Read current dimensions using terminal.getSize().
6. Register a WINCH handler if the application needs to react directly to resizes.
7. When data changes, update the snapshot and call ui.redraw().
8. Call ui.run() to start the UI loop.
9. In finally, restore signal handlers and clean up views/tasks.
10. Test with narrow, wide, short, and tall terminals.

## 15. Summary

TerminalUI manages the UI loop and provides redraw() to submit repaint requests to the event loop. Views should read data from a snapshot, render via Screen.Writer, and use the provided rectangle to bound content. When the model changes, update the snapshot and call redraw(); never write directly to the terminal while a full-screen UI is active.

JLine Terminal.getSize() provides the current column and row counts. Use these dimensions in setFullScreenViewRect or setNonfullScreenViewRect so layouts adapt to the terminal. To react to resizing, listen for Terminal.Signal.WINCH, read the new size, and request a redraw. Testing across multiple dimensions helps catch clipped text, out-of-bounds drawing, and excessive redraws.

## References

- [Spring Shell 3.2.8 — Terminal UI Introduction](https://docs.spring.io/spring-shell/reference/3.2/tui/intro/index.html) — initializing TerminalUIBuilder, configuring BoxView, setting root view, and running the event loop.
- [Spring Shell 3.3.0 TerminalUI API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUI.html) — configure, setRoot, run, redraw, setFullScreenViewRect, and setNonfullScreenViewRect.
- [Spring Shell 3.3.0 TerminalUIBuilder API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUIBuilder.html) — creating and configuring TerminalUI.
- [Spring Shell 3.3.0 AbstractView API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/AbstractView.html) — setDrawFunction, draw, and view event loop management.
- [Spring Shell 3.3.0 BoxView API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/BoxView.html) — view with title, border, padding, and draw callback.
- [Spring Shell 3.3.0 Screen API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/screen/Screen.html) — virtual drawing surface, writer builder, and screen resize.
- [Spring Shell 3.3.0 EventLoop API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/event/EventLoop.html) — dispatching messages, key events, mouse events, and system events.
- [Spring Shell 3.3.0 ShellMessageBuilder API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/message/ShellMessageBuilder.html) — creating redraw and UI messages.
- [JLine Terminal Handling](https://jline.github.io/docs/terminal/) — obtaining terminal size, checking interactive mode, and handling resize signals.
