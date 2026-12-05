# Terminal Size, Line Wrapping, and Responsive Layout

Terminals do not have a fixed size. A user might open a 140-column window, shrink it to 60 columns, connect over SSH with a short terminal, or run a command in a non-TTY environment. If a CLI always prints tables with fixed column widths, content can overflow, get truncated, or become hard to read.

Spring Shell uses JLine to work with the terminal in interactive mode. JLine provides the current size, resize signals, and utilities for handling text by display cell count. Spring Shell also provides a table-building API that takes available width to compute column sizes and wrap text. This lesson guides you through using those capabilities to display cleanly on both wide and narrow terminals.

## 1. Terminals Are Measured in Columns and Rows

Terminal dimensions are represented by two values:

| Property | Meaning | Example |
| --- | --- | --- |
| Columns | Number of character cells horizontally | `120` columns |
| Rows | Number of display lines vertically | `30` rows |

A terminal of size `120 x 30` means the display window has 120 columns and 30 rows. A column is a display cell unit, not the number of UTF-8 bytes or Java `char` elements.

Width affects how tables, headings, and long text are laid out. Height affects how many lines can be shown at once, menu sizes, and pagination. You should not assume every user has an 80-column by 24-row terminal.

## 2. Reading Terminal Size with JLine

In Spring Shell 4.0.3, the JLine configuration provides an `org.jline.terminal.Terminal` bean for the interactive shell. You can inject this bean into a command or presentation service to read the current dimensions:

```java
import org.jline.terminal.Size;
import org.jline.terminal.Terminal;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class TerminalCommands {

    private final Terminal terminal;

    public TerminalCommands(Terminal terminal) {
        this.terminal = terminal;
    }

    @Command(name = "terminal-size")
    public String terminalSize() {
        Size size = terminal.getSize();
        return "Terminal size: " + size.getColumns()
                + " columns x " + size.getRows() + " rows";
    }
}
```

`Terminal.getSize()` returns a `Size`; use `getColumns()` and `getRows()` to read the column and row counts. Spring Shell 4.0.3 creates the terminal via `JLineShellAutoConfiguration`/`DefaultJLineShellConfiguration`. <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/JLineShellAutoConfiguration.html" title="JLineShellAutoConfiguration API — Spring Shell 4.0.3"/> · <Link url="https://jline.org/versions/3.x/docs/terminal/" title="JLine 3 — Terminal API"/>.

The example above is for applications that have a JLine terminal bean. If the application also runs with a non-JLine runner or in non-interactive mode, use `ObjectProvider<Terminal>` or a separate width configuration to avoid a hard dependency on an interactive terminal.

## 3. Handling Unknown Dimensions

In emulated terminals, pipes, or non-TTY environments, dimensions may be `0` or fail to be detected accurately. Do not pass those raw values directly into column width calculations or pagination.

```java
Size size = terminal.getSize();

int columns = size.getColumns();
int rows = size.getRows();

if (columns <= 0) {
    columns = 80;
}
if (rows <= 0) {
    rows = 24;
}
```

80 columns and 24 rows are common fallback values, not mandatory dimensions for every terminal. If the application has a `cli.output.width` property, you can prefer that setting when a terminal cannot be detected. For machine-readable output such as JSON, keep the data structure stable and do not insert line wraps based on terminal width.

JLine notes that size detection may not work in non-interactive terminals; when building interactive interfaces, provide sensible fallbacks and inform the user if the terminal is too small for a specialized screen. <Link url="https://jline.org/docs/troubleshooting/" title="JLine Troubleshooting — Terminal Size"/>.

## 4. Using Width to Choose a Layout

Instead of forcing every terminal to use the same table, define a few layout thresholds. These thresholds are application design choices, not Spring Shell limitations.

| Width | Suggested Layout | Presentation |
| ---: | --- | --- |
| Under 60 columns | Compact | Each record as a vertical key-value group |
| 60–99 columns | Medium | Condensed table keeping only essential columns |
| 100+ columns | Wide | Multi-column table with detailed descriptions |

For example, a project list can display a table `ID | Name | Status | Updated` on a wide terminal. On a narrow terminal, drop the updated column and render each project across three lines. Users can still read the core information without horizontal scrolling.

Do not pick thresholds based solely on one development machine. Test on 60, 80, 100, and 140 column terminals to see whether the layout works under real conditions.

## 5. Building Tables for Available Width

Spring Shell 4.0.3 includes `TableModel`, `TableBuilder`, and `Table`. `Table.render(int totalAvailableWidth)` accepts the total width permitted. By default, `TableBuilder` applies an automatic column-sizing strategy, trying to make use of available space and wrapping at spaces when needed.

The following example builds a project list table and passes the terminal width to the renderer:

```java
import java.util.List;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModel;

public String renderProjects(List<ProjectSummary> projects, int terminalColumns) {
    TableModel model = new TableModel() {

        @Override
        public int getRowCount() {
            return projects.size() + 1;
        }

        @Override
        public int getColumnCount() {
            return 3;
        }

        @Override
        public Object getValue(int row, int column) {
            if (row == 0) {
                return switch (column) {
                    case 0 -> "ID";
                    case 1 -> "Project Name";
                    default -> "Status";
                };
            }

            ProjectSummary project = projects.get(row - 1);
            return switch (column) {
                case 0 -> project.id();
                case 1 -> project.name();
                default -> project.status();
            };
        }
    };

    int availableWidth = Math.max(20, terminalColumns - 2);
    Table table = new TableBuilder(model).build();
    return table.render(availableWidth);
}
```

`ProjectSummary` is an application data type with `id()`, `name()`, and `status()` accessors. The first row in the example is the header. Two subtracted columns reserve left and right margins; adjust according to any borders or prefixes your application adds to output.

The `Table` API applies formatters, column size constraints, wrapping policies, and per-cell alignment. <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html" title="Table API — Spring Shell 4.0.3"/> · <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html" title="TableBuilder API — Spring Shell 4.0.3"/>.

## 6. Choosing Table vs. Key-Value Layout

Tables work best when users need to compare multiple records across the same set of attributes. Key-value layouts work best when the terminal is narrow or each record has uneven amounts of content.

```text
ID: PRJ-102
Name: Order Management Portal
Status: Deploying

ID: PRJ-103
Name: Inventory Sync
Status: Pending
```

Example of choosing a layout inside a command:

```java
import java.util.List;
import org.springframework.shell.core.command.annotation.Command;

// Assume the class already has Terminal and ProjectService injected.
@Command(name = "projects")
public String projects() {
    List<ProjectSummary> values = projectService.findAll();
    int columns = terminal.getSize().getColumns();
    if (columns <= 0) {
        columns = 80;
    }

    if (columns < 60) {
        return renderKeyValue(values);
    }
    return renderProjects(values, columns);
}
```

`renderKeyValue` and `renderProjects` are separate presentation methods. Separating them keeps formatting logic out of the command and makes each layout easier to test.

## 7. Wrapping Lines at Word Boundaries

When a paragraph exceeds the column width, wrap at the nearest space to keep words intact. `TableBuilder` defaults to wrapping at spaces. Spring Shell also provides `DelimiterTextWrapper`, a `TextWrapper` that breaks on a delimiter; the default delimiter is a space.

For tables, you can apply a wrapper to a cell or group of cells using `TableBuilder.CellMatcherStub.addWrapper(...)`. `TextWrapper.wrap(...)` takes the original content and column width, returning lines fitted to that width. <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/DelimiterTextWrapper.html" title="DelimiterTextWrapper API — Spring Shell 4.0.3"/> · <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TextWrapper.html" title="TextWrapper API — Spring Shell 4.0.3"/>.

Avoid arbitrarily splitting mid-word when displaying descriptive sentences. For URLs, file paths, UUIDs, or strings without spaces, choose a dedicated policy: character wrapping, truncation with `…`, or printing the full string on its own line so users can copy it.

## 8. Handling Long Strings Without Spaces

A space-based wrapping strategy cannot split a long token such as:

```text
https://example.internal/api/v1/deployments/very-long-resource-identifier
```

If kept intact inside a narrow cell, it can overflow the table. There are three common ways to handle this:

| Approach | When to Use | Example |
| --- | --- | --- |
| Truncate | The column is only for quick identification | `https://example...` |
| Break token | The user needs to read the entire value | Break at `/`, `-`, or safe characters |
| Separate line | The value needs to be copied accurately | Print the URL on a line under a `URL:` label |

If truncating, do not lose the original data. You can show the shortened value in the table and provide a `show <id>` command to view it in full. For JSON or CSV output, always keep the original value; do not truncate machine-readable data just because a terminal is narrow.

## 9. Terminal Height and Pagination

Rows indicate the number of vertical display lines. When printing long lists, you can use height to determine the number of records per page:

```java
int rows = terminal.getSize().getRows();
if (rows <= 0) {
    rows = 24;
}

int reservedRows = 5; // header, status, prompt, and spacing
int pageSize = Math.max(1, rows - reservedRows);
```

`pageSize` is only an expected line count per page; if a single record wraps across multiple lines, count actual rendered lines rather than records. For large lists, support `--limit`/`--offset`, `--page`, or filter options so users do not have to print everything.

In interactive mode, you can use an appropriate selector or pager component. In non-interactive mode, do not wait for user keypresses to advance pages; print data with clear limits or export to a file.

## 10. Responding When the User Resizes the Window

JLine emits a `WINCH` signal when the terminal size changes. Applications with full-screen or self-drawn interfaces can register a signal handler, re-read `terminal.getSize()`, and re-render to match the new dimensions.

Minimal example flagging a re-render:

```java
import java.util.concurrent.atomic.AtomicBoolean;
import org.jline.terminal.Size;
import org.jline.terminal.Terminal;

AtomicBoolean resizeRequested = new AtomicBoolean(false);

terminal.handle(Terminal.Signal.WINCH,
        signal -> resizeRequested.set(true));

// In the UI event loop:
if (resizeRequested.getAndSet(false)) {
    Size newSize = terminal.getSize();
    renderScreen(newSize.getColumns(), newSize.getRows());
}
```

Do not perform complex rendering directly inside the signal handler. Set a flag or dispatch an event to the UI event loop and redraw on the appropriate thread. If registering a handler yourself in a component, save and restore the previous handler when the component finishes so you do not overwrite how JLine manages signals. <Link url="https://jline.org/docs/advanced/terminal-size/" title="JLine — Terminal Size and Resize Events"/>.

For regular commands that only print a result once, you do not need to handle resize signals yourself. Simply read the width right before rendering. Resize listeners are suited for TUIs, dashboards, or continuously updating screens.

## 11. UI Components Can Receive `terminalWidth`

In Spring Shell 4.0.3, `ComponentContext` has an `Integer` property named `terminalWidth`; the value may be `null` if not set. Renderers use this context to adjust layout:

```java
Integer width = context.getTerminalWidth();
int availableWidth = (width == null || width <= 0) ? 80 : width;

if (availableWidth < 60) {
    return renderCompact(context);
}
return renderWide(context, availableWidth);
```

In an actual renderer, `context` is the component's concrete context type, such as `StringInputContext` or an application-defined context. The render documentation describes `terminalWidth` as the terminal width and notes that it may be unset. <Link url="https://docs.spring.io/spring-shell/reference/components/ui/render.html" title="Component Render — Spring Shell 4.0.3"/> · <Link url="https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/component/context/ComponentContext.html" title="ComponentContext API — Spring Shell 4.0.3"/>.

## 12. Unicode Width Differs from `String.length()`

Java's `String.length()` counts UTF-16 code units, not terminal display cells. A CJK character typically occupies two columns; combining marks can occupy zero columns; emoji may consist of multiple code points yet render as a single grapheme cluster on the terminal.

Example:

```java
import org.jline.utils.WCWidth;

int latinWidth = WCWidth.wcwidth('A');       // 1 column
int cjkWidth = WCWidth.wcwidth(0x4F60);      // usually 2 columns
int combiningWidth = WCWidth.wcwidth(0x0301); // 0 columns
```

`WCWidth.wcwidth(int)` takes a Unicode code point and returns its display cell width. Spring Shell 4.0.3 uses JLine 3.30.13. For strings containing composite emoji, flags, or combining characters, do not merely sum the width of each `char`; handle grapheme clusters and test how target terminals display them. <Link url="https://www.javadoc.io/doc/org.jline/jline/3.30.13/org/jline/utils/WCWidth.html" title="WCWidth API — JLine 3.30.13"/> · <Link url="https://jline.org/versions/3.x/docs/advanced/unicode-support/" title="JLine 3 — Unicode Support"/>.

When aligning columns manually, do not use `String.length()` to pad spaces for Vietnamese, Japanese, or emoji content. Use a display-width-aware renderer, or let Table/JLine handle alignment. Always test on the terminals and fonts used by your target audience.

## 13. Colors and Control Sequences Occupy Zero Display Columns

ANSI escape sequences change colors, make text bold, or move the cursor. Those control bytes are not visible characters. If you measure the raw ANSI string length with `String.length()`, the result will exceed the true display width and misalign columns.

In JLine, use `AttributedString` and `AttributedStyle` to attach styles to content instead of manually concatenating escape sequences into strings and measuring length. When printing, JLine converts attributed strings into ANSI sequences appropriate for the terminal. <Link url="https://jline.org/docs/advanced/attributed-strings/" title="JLine — Attributed Strings"/>.

Always provide a colorless display option. Terminals may lack color support or users may disable colors in automation environments. Do not use color as the sole signal to distinguish success, warnings, and errors; include text labels such as `OK`, `WARN`, or `ERROR`.

## 14. Interactive Output vs. Non-Interactive Output

Terminal width should only affect presentation for humans. When commands are invoked in scripts or CI, output needs to be stable and easy to parse.

| Mode | Appropriate Presentation |
| --- | --- |
| JLine interactive | Flexible tables, wrapping, colors, and pagination |
| Terminal with unknown size | Fallback width, compact layout, no full-screen drawing |
| Script/CI | Clear output lines, stable exit codes, no keypress prompts |
| JSON/CSV | Fixed schema, no terminal-dependent borders, colors, or line wrapping |

You can provide `--format table|json|csv`. `table` uses terminal width; `json` and `csv` preserve a stable structure for other programs to consume. Do not automatically switch output to JSON simply because no TTY is detected if doing so breaks your published CLI contract.

## 15. Testing Layouts Across Multiple Sizes

One run on a development terminal is not enough to prove a layout is responsive. Test across multiple dimensions and varying data widths.

| Simulated Size | Cases to Check |
| --- | --- |
| 40 x 12 | Compact layout, no horizontal overflow, few lines |
| 60 x 20 | Condensed table and wrapped descriptions |
| 80 x 24 | Default layout |
| 120 x 30 | Wide table and extra columns |
| 0 x 0 or unknown | Fallback for non-TTY |

Additional checks:

- Very long project names, URLs, paths, and UUIDs without spaces.
- Accented Vietnamese, CJK characters, emoji, and combining marks.
- Shrinking and expanding the terminal while a TUI is displayed.
- Content longer than terminal height and pagination behavior.
- Terminals without color or box-drawing character support.
- JSON/CSV output remaining unchanged across terminal widths.

Spring Shell provides `ShellTestClient` to test command output and behavior. To verify resize signals, actual column counts, and how a terminal renders Unicode, also run integration tests with a pseudo-terminal or terminal emulator; pure unit tests do not fully simulate all terminal characteristics. <Link url="https://docs.spring.io/spring-shell/reference/testing.html" title="Spring Shell — Testing"/>.

## 16. Common Errors

| Symptom | Cause | How to Fix |
| --- | --- | --- |
| Table overflows to the right | Using fixed width or failing to subtract margins/borders | Read `getSize().getColumns()` and pass width to `Table.render` |
| Table is too cramped | Too many columns or large minimum column widths | Drop secondary columns, switch to a key-value layout |
| Content split mid-word | Using substring by character count | Use word wrapping or `TextWrapper` |
| URL/UUID still overflows | Wrapper only breaks at spaces | Truncate, break on delimiters, or print on a separate line |
| Vietnamese column alignment is off | Using `String.length()` | Compute display width with JLine or use a Unicode-aware renderer |
| Resize does not update UI | Not re-reading terminal size or not handling `WINCH` in TUI | Flag redraw and re-render from the event loop |
| UI breaks when piped | No TTY or size equals 0 | Use fallback dimensions and non-interactive output mode |
| Colors misalign columns | Measuring raw strings containing ANSI escapes | Use JLine's `AttributedString` |
| CI output varies by machine | Using interactive layout for machine-readable output | Provide JSON/CSV or a stable format |

## 17. Comprehensive Hands-On Exercise

Create a `projects` command that displays a project list responsively for the terminal:

1. Inject `org.jline.terminal.Terminal` in a Spring Shell application running JLine.
2. Read `columns` and `rows` from `terminal.getSize()`; set fallbacks when dimensions are unknown.
3. Use `TableModel` and `TableBuilder` to render the list on wide terminals.
4. When the terminal is narrower than 60 columns, switch to a vertical key-value layout.
5. Constrain table width with `Table.render(totalAvailableWidth)` and verify margins.
6. Test long descriptions, URLs, UUIDs, and Vietnamese project names; choose appropriate wrapping or truncation.
7. If building a TUI, handle `WINCH` to re-render when the terminal resizes.
8. Add `--format json` so machine-readable output does not depend on terminal width.
9. Test at 40, 60, 80, and 120 columns as well as in a non-TTY environment.

After the exercise, you should be able to explain why terminals use columns/rows, how to choose layouts by width, why `String.length()` is not display width, and why CI output needs to be separated from interactive UI.

## 18. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Terminal geometry | Correctly read columns and rows using JLine `Terminal` |
| Fallback | Handle unknown sizes or non-TTY environments |
| Responsive layout | Choose among wide table, condensed table, and key-value layout |
| Table rendering | Pass available width to `Table.render(...)` |
| Wrapping | Break at word boundaries and handle tokens without spaces |
| Resize | Re-render TUI when receiving resize signals |
| Unicode | Distinguish code units, code points, and display cell width |
| Styling | Prevent ANSI escape sequences from skewing width measurements |
| Automation | Keep JSON/CSV output stable and terminal-independent |
| Testing | Test multiple sizes and non-interactive terminals |

## References

- [Spring Shell 4.0.3 — JLineShellAutoConfiguration](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/JLineShellAutoConfiguration.html)
- [Spring Shell 4.0.3 — Table API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html)
- [Spring Shell 4.0.3 — TableBuilder API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html)
- [Spring Shell 4.0.3 — TextWrapper API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TextWrapper.html)
- [Spring Shell 4.0.3 — Component Render](https://docs.spring.io/spring-shell/reference/components/ui/render.html)
- [JLine — Terminal Size](https://jline.org/docs/advanced/terminal-size/)
- [JLine — Terminal API](https://jline.org/docs/terminal/)
- [JLine — Unicode Support](https://jline.org/docs/advanced/unicode-support/)
- [JLine — Attributed Strings](https://jline.org/docs/advanced/attributed-strings/)
- [JLine 3.30.13 — WCWidth API](https://www.javadoc.io/doc/org.jline/jline/3.30.13/org/jline/utils/WCWidth.html)
