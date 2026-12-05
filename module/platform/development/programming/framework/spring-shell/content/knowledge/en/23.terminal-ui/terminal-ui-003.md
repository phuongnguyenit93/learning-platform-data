# BoxView, GridView, and Content Layout

When a command needs to display a dashboard or a screen with multiple content regions, printing lines with `System.out` makes it difficult to control position, dimensions, and layout when the terminal resizes. Spring Shell 3.x provides the `View` system to render UI within a terminal area. `BoxView` creates a content frame with a title and border; `GridView` arranges multiple child views by rows, columns, and cell spans.

This lesson belongs to the **Terminal UI 3.x** chapter. It focuses on the role of `BoxView`, drawing custom content inside a frame, laying out views with `GridView`, sizing rows and columns, spanning cells, and building responsive layouts based on terminal dimensions.

After this lesson, you will be able to:

- Distinguish `BoxView` from `GridView`.
- Create frames with a title, border, padding, and background.
- Draw content via `setDrawFunction(...)` and `Screen.Writer`.
- Add views to a grid using `addItem(...)`.
- Divide row and column sizes by absolute width or proportion.
- Use `rowSpan`, `colSpan`, and size thresholds to change layouts.
- Run a view inside a command using `ViewComponentBuilder`.
- Test and handle narrow terminals, resizing, focus, and view lifecycle.

## View, Control, and Screen

In Spring Shell 3.x Terminal UI, a `Control` is a component that receives a rectangular region (`Rectangle`) and draws content onto a `Screen`. `View` extends `Control`, representing a visual component that can contain nested views.

Core concepts:

| Component | Role |
| --- | --- |
| `View` | Visual interface component that can be drawn and can contain child views. |
| `Control` | Defines the active bounds and the method to draw onto a `Screen`. |
| `Screen` | Virtual display surface sitting between the application and the JLine terminal. |
| `Screen.Writer` | API for writing text, borders, and backgrounds onto the screen. |
| `TerminalUI` | Coordinates the terminal, event loop, key/mouse events, and view tree. |
| `ViewComponent` | Runs a view inside a non-fullscreen terminal region. |

Both `BoxView` and `GridView` are `View` implementations. `GridView` extends `BoxView`, so it can have an outer title/border while also managing child views in a grid.

## When to Use BoxView vs. GridView?

`BoxView` fits when you need a single framed content region: service status, project details, notifications, or descriptions. `GridView` fits when multiple regions must be arranged in a row/column layout.

| Need | Suitable Component | Example |
| --- | --- | --- |
| Display a single titled block of information | `BoxView` | Server connection status. |
| Draw text or custom details inside a fixed region | `BoxView` + `setDrawFunction(...)` | Summary of the latest deployment. |
| Place two or more frames side by side | `GridView` | CPU and memory cards. |
| Build a dashboard with rows/columns and multi-column cells | `GridView` | Operations dashboard. |
| Adapt layout by terminal width | `GridView` with `minGridWidth` thresholds | Single-column screen on narrow terminals, multi-column on wide terminals. |

There is no need to create a `GridView` if the screen only has one content area. Conversely, avoid computing coordinates manually for multiple `BoxView` components with scattered constants when a grid can manage positions and sizes for you.

## BoxView: A Content Frame with Title and Border

`BoxView` is a base view with an empty background and optional border/title. It can be used directly or as a superclass for custom views.

Commonly used methods:

| Method | Purpose |
| --- | --- |
| `setTitle(String)` | Sets the title placed along the top border edge. |
| `setShowBorder(boolean)` | Enables or disables the border. |
| `setBorderPadding(top, bottom, left, right)` | Sets padding inside the border. |
| `setTitleAlign(HorizontalAlign)` | Aligns the title. |
| `setTitleColor(int)` | Sets the title color. |
| `setTitleStyle(int)` | Sets the title display style. |
| `setFocusedTitleColor(int)` | Sets the title color when the view is focused. |
| `setFocusedTitleStyle(int)` | Sets the title style when the view is focused. |
| `setBackgroundColor(int)` | Sets the background color. |

Example creating an info frame:

```java
import org.springframework.shell.component.view.control.BoxView;

BoxView statusView = new BoxView();
statusView.setTitle("Deployment status");
statusView.setShowBorder(true);
statusView.setBorderPadding(1, 1, 2, 2);
```

`setTitle(...)` only displays the title when the border is enabled. `setBorderPadding(...)` accepts top, bottom, left, and right padding in order.

## Drawing Content with setDrawFunction

`BoxView` creates the frame but does not decide the domain content inside. `AbstractView` provides `setDrawFunction(BiFunction<Screen, Rectangle, Rectangle>)`, which is called after the view finishes drawing its background and basic frame. The callback receives the `Screen` and the view's `Rectangle`, and returns a rectangle.

`Screen.Writer` offers methods for writing text:

- `text(String, int x, int y)` to write at explicit coordinates.
- `text(String, Rectangle, HorizontalAlign, VerticalAlign)` to align text within a region.
- `border(...)` to draw a border at coordinates.
- `background(...)` to fill a region's background.

Example writing content inside a frame:

```java
import org.springframework.shell.component.view.control.BoxView;

BoxView statusView = new BoxView();
statusView.setTitle("Deployment status");
statusView.setShowBorder(true);
statusView.setBorderPadding(1, 1, 2, 2);

statusView.setDrawFunction((screen, rect) -> {
    var writer = screen.writerBuilder().build();
    writer.text("Environment: staging", rect.x() + 1, rect.y() + 1);
    writer.text("Status: READY", rect.x() + 1, rect.y() + 2);
    return rect;
});
```

`Rectangle` in Spring Shell 3.3.x is a record with `x()`, `y()`, `width()`, and `height()`. This allows content to be positioned relative to the view's current location and dimensions rather than fixed offsets from the top-left corner of the whole terminal.

If you need to center a line within the view area:

```java
import org.springframework.shell.geom.HorizontalAlign;
import org.springframework.shell.geom.VerticalAlign;

statusView.setDrawFunction((screen, rect) -> {
    var writer = screen.writerBuilder().build();
    writer.text(
        "All services are healthy",
        rect,
        HorizontalAlign.CENTER,
        VerticalAlign.CENTER);
    return rect;
});
```

The callback redraws content whenever the view renders. Keep the callback lightweight and draw only from already-prepared data; do not call network APIs or run database queries on each render. If data changes, update the model and request a UI redraw through the appropriate mechanism.

## GridView: Arranging Multiple Views by Rows and Columns

`GridView` is a layout container extending `BoxView`. Upon creation, the grid has no child views. Use `addItem(...)` to place a view at a specific position:

```java
grid.addItem(view, row, column, rowSpan, colSpan,
             minGridHeight, minGridWidth);
```

| Parameter | Meaning |
| --- | --- |
| `view` | Child view to place into the grid. |
| `row` | Starting row index, 0-based. |
| `column` | Starting column index, 0-based. |
| `rowSpan` | Number of rows the view spans. |
| `colSpan` | Number of columns the view spans. |
| `minGridHeight` | Minimum grid height required for this placement to apply. |
| `minGridWidth` | Minimum grid width required for this placement to apply. |

If `rowSpan` or `colSpan` is `0`, the view is not drawn at that placement. The `minGridHeight` and `minGridWidth` values are evaluated against the overall dimensions of the grid.

Example creating a 2-row, 2-column grid:

```java
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.shell.component.view.control.GridView;

GridView grid = new GridView();
grid.setShowBorder(true);
grid.setShowBorders(true);
grid.setTitle("Operations dashboard");

BoxView cpuView = new BoxView();
cpuView.setTitle("CPU");

BoxView memoryView = new BoxView();
memoryView.setTitle("Memory");

BoxView serviceView = new BoxView();
serviceView.setTitle("Services");

BoxView eventsView = new BoxView();
eventsView.setTitle("Recent events");

grid.addItem(cpuView, 0, 0, 1, 1, 0, 0);
grid.addItem(memoryView, 0, 1, 1, 1, 0, 0);
grid.addItem(serviceView, 1, 0, 1, 1, 0, 0);
grid.addItem(eventsView, 1, 1, 1, 1, 0, 0);
```

`setShowBorder(true)` enables the outer border inherited from `BoxView`; `setShowBorders(true)` enables the grid's internal divider lines. These two properties control two distinct border layers.

The resulting layout can be visualized as:

```text
┌─────────────────────────────────────────────┐
│              Operations dashboard           │
├──────────────────────┬──────────────────────┤
│ CPU                  │ Memory               │
│                      │                      │
├──────────────────────┼──────────────────────┤
│ Services             │ Recent events        │
│                      │                      │
└──────────────────────┴──────────────────────┘
```

## Sizing Columns and Rows

`GridView.setColumnSize(int...)` controls how column widths are distributed; `setRowSize(int...)` applies the same rules to row heights.

Size value rules:

- Values greater than `0`: absolute size in terminal cells.
- Values less than or equal to `0`: proportional share of the remaining space.
- `0` is treated the same as `-1`.
- `-3` receives three times the share of a `-1` column.

Example:

```java
grid.setColumnSize(-1, -2);
grid.setRowSize(0, 0);
```

Two columns are split in a `1:2` ratio; two rows are divided equally. If `setColumnSize(...)` is not called, active columns default to equal widths. Columns whose sizes are declared still reserve space in the layout even if no view is placed in them yet.

You can mix absolute and proportional sizes:

```java
grid.setColumnSize(24, -1, -2);
```

The first column is 24 cells wide; the remaining space is divided in a `1:2` ratio between the next two columns. Absolute sizes do not include the separator space between columns.

## Minimum Grid Dimensions

`setMinSize(minWidth, minHeight)` sets minimum dimensions for the grid. Minimum limits are always respected when calculating row and column sizes.

```java
grid.setMinSize(60, 12);
```

This means the grid may require at least 60 cells in width and 12 cells in height. If the terminal is smaller than the minimum size, the layout can overflow the available terminal area. Therefore, choose minimum bounds based on actual content and test with narrow terminals.

## Spanning Multiple Rows or Columns

`rowSpan` and `colSpan` allow a view to span multiple cells. For example, an overview panel spanning the entire top row above two smaller panels:

```java
grid.addItem(summaryView, 0, 0, 1, 2, 0, 0);
grid.addItem(cpuView,     1, 0, 1, 1, 0, 0);
grid.addItem(memoryView,  1, 1, 1, 1, 0, 0);
```

`summaryView` starts at row `0`, column `0` and spans one row and two columns. The remaining two views sit side by side on the next row.

When a view spans multiple cells, check the view's render bounds and content to avoid text or borders overlapping grid divider lines.

## Adaptive Layout by Terminal Size

`GridView.addItem(...)` lets you add the same view multiple times at different positions, each with `minGridHeight` and `minGridWidth` thresholds. The grid picks the placement that best matches its current size. This makes it possible to use a single-column layout on narrow terminals and a multi-column layout on wide terminals.

Example of the same summary panel arranged differently by width:

```java
// Hide the panel in overly narrow layouts.
grid.addItem(summaryView, 0, 0, 0, 0, 0, 0);

// When the grid is at least 90 cells wide, the panel spans the first two columns.
grid.addItem(summaryView, 0, 0, 1, 2, 0, 90);

// When the grid is at least 140 cells wide, the panel moves to a different position and size.
grid.addItem(summaryView, 1, 1, 1, 2, 0, 140);
```

In each call, the last two arguments are the height and width thresholds respectively. When multiple placements for the same view satisfy the condition, the placement with higher minimum thresholds takes precedence; if thresholds are equal, the placement added last is chosen. Setting `rowSpan` or `colSpan` to `0` is a way to hide a view in a layout variant.

To keep the layout identical across all sizes, pass `0` for both `minGridHeight` and `minGridWidth`. For adaptive layouts, choose thresholds based on the minimum content width a panel needs to avoid truncation.

## Borders and Padding

`GridView` inherits frame properties from `BoxView` and adds divider borders between cells:

| Method | Scope |
| --- | --- |
| `setShowBorder(true)` | Outer border of the entire grid. |
| `setShowBorders(true)` | Internal row/column divider lines inside the grid. |
| `setTitle(...)` | Title on the outer border. |
| `setBorderPadding(...)` | Padding inside the outer frame. |

You do not need to enable all borders on every screen. For multi-panel dashboards, internal borders help users distinguish individual areas; for simple layouts, keeping only the outer border or using whitespace for separation may be cleaner.

## Running Views in a Spring Shell 3.x Command

In Spring Shell 3.x, `AbstractShellComponent` provides `getViewComponentBuilder()` to construct a `ViewComponent`. This builder is auto-configured with the terminal, `TerminalUIBuilder`, and executor.

`ViewComponentBuilder.build(view)` creates a component to run the view in a non-fullscreen terminal area. `runBlocking()` runs the event loop until the component requests exit. `setUseTerminalWidth(true)` is enabled by default.

Example command displaying a dashboard:

```java
import org.springframework.shell.component.view.control.BoxView;
import org.springframework.shell.component.view.control.GridView;
import org.springframework.shell.standard.AbstractShellComponent;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class DashboardCommands extends AbstractShellComponent {

    @ShellMethod(key = "dashboard", value = "Display dashboard")
    public void dashboard() {
        BoxView cpu = createPanel("CPU", "Usage: 42%");
        BoxView memory = createPanel("Memory", "Used: 6.2 GB");
        BoxView services = createPanel("Services", "3 services healthy");
        BoxView events = createPanel("Recent events", "No new alerts");

        GridView grid = new GridView();
        grid.setTitle("System dashboard");
        grid.setShowBorder(true);
        grid.setShowBorders(true);
        grid.setBorderPadding(1, 1, 2, 2);
        grid.setColumnSize(-1, -1);
        grid.setRowSize(0, 0);

        grid.addItem(cpu, 0, 0, 1, 1, 0, 0);
        grid.addItem(memory, 0, 1, 1, 1, 0, 0);
        grid.addItem(services, 1, 0, 1, 1, 0, 0);
        grid.addItem(events, 1, 1, 1, 1, 0, 0);

        getViewComponentBuilder()
            .build(grid)
            .runBlocking();
    }

    private BoxView createPanel(String title, String message) {
        BoxView view = new BoxView();
        view.setTitle(title);
        view.setShowBorder(true);
        view.setBorderPadding(1, 1, 1, 1);
        view.setDrawFunction((screen, rect) -> {
            var writer = screen.writerBuilder().build();
            writer.text(message, rect.x() + 1, rect.y() + 1);
            return rect;
        });
        return view;
    }
}
```

The command builds the panels, places them into `GridView`, and runs the view via `ViewComponentBuilder`. In a real application, CPU, memory, and service data should be fetched from services before drawing. Do not invoke services inside `setDrawFunction(...)`, as the callback may execute repeatedly during terminal redraws or resizes.

## Full-Screen TerminalUI

If you want to manage an independent full-screen terminal UI yourself, you can use `TerminalUIBuilder` and `TerminalUI`:

```java
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.component.view.control.GridView;

TerminalUI terminalUI = terminalUIBuilder.build();
GridView root = new GridView();

terminalUI.configure(root);
terminalUI.setRoot(root, true);
terminalUI.run();
```

`TerminalUI` coordinates the terminal, event loop, and view tree. `configure(view)` wires the event loop, theme resolver, theme name, and view service into the view. `setRoot(view, true)` sets the root view in full-screen mode; `run()` starts the UI loop.

In typical Spring Shell commands, `ViewComponentBuilder` is usually more suitable because it manages the view in a non-fullscreen terminal area and integrates directly with `AbstractShellComponent`.

## Focus, Events, and View Lifecycle

`View` can receive focus and provide a `KeyHandler` or `MouseHandler`. `GridView` manages the positioning of child views; child views are responsible for handling their own keyboard or mouse interactions. `GridView` does not provide default bindings or business events on its own.

Key points to remember:

- `init()` initializes the view and invokes `initInternal()`.
- `draw(...)` renders the background and then the inner content.
- `setDrawFunction(...)` registers a draw callback invoked after the view itself is drawn.
- `destroy()` cleans up running view state so the view can be garbage collected.
- `ViewComponent.exit()` requests exiting the event loop.

If you build custom child views that register key/mouse bindings or reactive resources, release them in the appropriate lifecycle phase. Avoid holding references to closed views inside singleton beans if each dashboard invocation constructs a new view tree.

## Testing Layouts

Testing should be done at two levels:

1. **Configuration tests:** verify views are added at the expected row/column, span, border, and sizing strategy.
2. **Terminal tests:** run the view in a simulated terminal, checking content, borders, resizing, focus, and how the layout adapts to dimensions.

Cases to cover:

- Wide terminals and narrow terminals.
- Grids with equal column proportions and grids with unequal proportions.
- Views spanning multiple columns or rows.
- Views hidden when span is `0`.
- Multiple responsive placements for the same view.
- Content longer than the view area.
- Exiting `ViewComponent` and reopening the dashboard.

Spring Shell 3.3.x includes terminal test support and `ShellTestClient`; for TUI layouts, inspect the screen buffer after running the view in a simulated terminal or appropriate integration test. Testing on a real terminal is also useful because fonts, character widths, and Unicode support can vary across environments.

## Common Issues

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Frame has a border but no content | `BoxView` only draws the frame; no draw function or child view is registered. | Use `setDrawFunction(...)` or place views inside `GridView`. |
| Title is not displayed | Border is disabled. | Call `setShowBorder(true)`. |
| Grid is empty | `addItem(...)` was not called. | Add child views and specify their positions. |
| Row/column dividers are missing | `setShowBorders(false)` or not enabled. | Call `setShowBorders(true)`. |
| Columns have unexpected widths | `setColumnSize(...)` values are interpreted as ratios or absolute sizes differently than expected. | Verify the sign and proportion of each value. |
| Grid is wider than the terminal | `setMinSize(...)` or absolute sizes exceed the terminal area. | Reduce minimum sizes and test with narrow terminals. |
| View does not appear at small sizes | `minGridWidth`/`minGridHeight` threshold is not met or span is `0`. | Check the last two arguments of `addItem(...)` and the span values. |
| Responsive layout picks the wrong placement | Multiple placements match or thresholds are misconfigured. | Check thresholds; placements with higher thresholds take precedence. |
| Content overlaps the border | Draw callback uses coordinates outside the inner region of the view. | Offset from `rect.x()`, `rect.y()` and leave room for border padding. |
| Dashboard hangs the command | `ViewComponent.runBlocking()` is still running the event loop. | Use an appropriate exit action or call `ViewComponent.exit()` from a control thread. |

## Pre-Release TUI Checklist

- [ ] Chosen `BoxView` for single frames and `GridView` for multi-region layouts.
- [ ] Each BoxView has an appropriate title and border.
- [ ] Padding prevents content from touching border lines.
- [ ] Content is drawn with `Screen.Writer` inside the draw function.
- [ ] Grid has child views with explicit row/column placements.
- [ ] Proportions or absolute widths are defined for columns and rows.
- [ ] `rowSpan` and `colSpan` match the intended area.
- [ ] Responsive thresholds fit terminal widths.
- [ ] Verified `setMinSize(...)` does not cause layout overflow.
- [ ] Views run and exit via `ViewComponent` or `TerminalUI` following the proper lifecycle.
- [ ] Tested narrow terminals, resizing, and long data.

## Key Takeaways

`BoxView` creates a frame with a title, border, padding, and background; use `setDrawFunction(...)` to render content with `Screen.Writer`. `GridView` extends `BoxView` and arranges child views by rows and columns via `addItem(...)`. `setColumnSize(...)` and `setRowSize(...)` support absolute or proportional sizing; `rowSpan`/`colSpan` allow a view to span multiple cells; the final two thresholds of `addItem(...)` enable responsive layouts. In a Spring Shell 3.x command, you can run a view using `getViewComponentBuilder().build(view).runBlocking()`.

## References

- [Spring Shell 3.3.0 API — `BoxView`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/BoxView.html): border, title, padding, background, and content region.
- [Spring Shell 3.3.0 API — `GridView`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/GridView.html): adding views, row/column sizing, spans, minimum dimensions, and adaptive layout.
- [Spring Shell 3.3.0 API — `AbstractView`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/control/AbstractView.html): draw lifecycle, `setDrawFunction`, focus, event loop, and destroy.
- [Spring Shell 3.3.0 API — `Screen`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/screen/Screen.html): virtual screen and `writerBuilder()`.
- [Spring Shell 3.3.0 API — `Screen.Writer`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/screen/Screen.Writer.html): writing text, borders, and backgrounds.
- [Spring Shell 3.3.0 API — `ViewComponentBuilder`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/ViewComponentBuilder.html): creating a ViewComponent from a view.
- [Spring Shell 3.3.0 API — `ViewComponent`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/ViewComponent.html): running blocking/async and requesting event loop exit.
- [Spring Shell 3.3.0 API — `AbstractShellComponent`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/AbstractShellComponent.html): accessing `getViewComponentBuilder()` in a shell component.
- [Spring Shell 3.3.0 API — `TerminalUI`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUI.html): managing the root view, event loop, and full-screen terminal UI.
