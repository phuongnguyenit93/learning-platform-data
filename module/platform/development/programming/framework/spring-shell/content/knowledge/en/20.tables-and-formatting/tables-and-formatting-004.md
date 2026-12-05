# Handling Empty Cells, Multi-Line Content, and Overly Long Strings

When displaying data in a CLI table, cells do not always contain short, tidy strings. A cell can be `null`, an empty string, multi-line content, a very long path, or a description that exceeds the terminal width. Without normalization, the table can become hard to read, misaligned, or take up too much of the screen.

Spring Shell 4.x provides a table API that separates value formatting, column width calculation, content wrapping, and alignment. This guide shows how to handle these data cases with `Formatter`, `TextWrapper`, `SizeConstraints`, and `CellMatcher`, along with notes on Unicode and untrusted data.

## 1. Table Cells Can Hold Many Kinds of Data

Before choosing a presentation, distinguish the following cases:

| Source value | Possible meaning | Recommended display |
|---|---|---|
| `null` | No value or not yet provided | `—` or `(not set)` |
| `""` | Value is present but empty | `(empty)` |
| `"   "` | Contains only whitespace | `(blank)` or normalize to empty |
| `"Line 1\nLine 2"` | Content with intentional line breaks | Preserve lines or wrap to column width |
| Long URL/path/hash | String without natural break points | Truncate with `...` or allow scrolling/detail view |
| Long description with spaces | Natural prose | Wrap at word boundaries |
| Vietnamese, CJK, or emoji | Characters with varying display widths | Measure in terminal columns, not `String.length()` |

Do not collapse all cases into an empty string. `null`, empty, and blank can carry distinct business meanings. Choose placeholders that fit the data the command displays.

## 2. Table Rendering Pipeline in Spring Shell 4

Spring Shell 4 places its table API in the `org.springframework.shell.jline.tui.table` package. `Table` takes a `TableModel` containing raw data. During rendering, the main steps run in order:

1. **Formatter:** converts a cell value into one or more lines of text.
2. **Size constraints:** determines the minimum and maximum width of each column.
3. **Text wrapper:** wraps or crops lines to the calculated column width.
4. **Aligner:** aligns left, center, or right and pads spaces so cells line up.

By default, `TableBuilder` formats with `toString()`, splits strings on newlines, auto-sizes columns, wraps at spaces, and left-aligns. You can override each strategy for all cells, a column, a row, a single cell, or cells of a specific type via `CellMatcher`.

Key APIs:

| API | Role |
|---|---|
| `TableModel` / `TableModelBuilder` | Supplies data by row and column |
| `Formatter` | Converts a value into a `String[]` of display lines |
| `SizeConstraints` | Determines cell/column width |
| `TextWrapper` | Wraps or crops content to width |
| `Aligner` | Aligns content inside a cell |
| `CellMatchers` | Selects cells for applying a formatter, sizer, wrapper, or aligner |
| `Table.render(int)` | Renders the table for the given terminal width |

## 3. Handling `null`, Empty, and Blank Before Rendering

`TableModel.getValue(row, column)` is allowed to return `null`. Therefore, an application should define how missing values appear rather than leaving users to guess what `"null"` or a blank cell means.

Example convention:

```text
ID    NAME       EMAIL
101   An         an@example.com
102   Binh       —
103   Chi        (empty)
104   Dung       (blank)
```

In the table above:

- `—` indicates the source value is `null`.
- `(empty)` indicates a string exists but has zero characters.
- `(blank)` indicates a string containing only whitespace.

If the application does not need to distinguish empty and blank, you can normalize both to the same placeholder. Use one consistent convention across all commands so users do not have to learn multiple interpretations.

If a terminal or font does not render the em dash `—` cleanly, use an ASCII placeholder such as `(none)` or `-` to ensure compatibility.

### Creating a Formatter for Empty Values and Line Breaks

`DefaultFormatter` uses `Object.toString()` and splits content on newlines. When you need dedicated placeholders for `null`, empty, and blank values, write a custom `Formatter`.

```java
import org.jline.utils.AttributedString;
import org.springframework.shell.jline.tui.table.Formatter;

public class SafeCellFormatter implements Formatter {

    @Override
    public String[] format(Object value) {
        if (value == null) {
            return new String[] { "—" };
        }

        String text = AttributedString.stripAnsi(value.toString())
                .replace("\r\n", "\n")
                .replace('\r', '\n')
                .replace('\t', ' ');

        StringBuilder sanitized = new StringBuilder();
        text.codePoints()
                .filter(codePoint -> codePoint == '\n' || !Character.isISOControl(codePoint))
                .forEach(sanitized::appendCodePoint);
        text = sanitized.toString();

        if (text.isEmpty()) {
            return new String[] { "(empty)" };
        }
        if (text.isBlank()) {
            return new String[] { "(blank)" };
        }

        return text.split("\n", -1);
    }
}
```

`AttributedString.stripAnsi(...)` strips ANSI escape sequences from cell data; the subsequent filter removes remaining control characters while preserving newlines. `split("\\n", -1)` preserves trailing empty lines. This is useful when multi-line content has a meaningful trailing newline. If preserving trailing empty lines is unnecessary, use a different normalization policy, but decide explicitly to avoid inconsistent output.

For data from external sources, consider stripping unwanted control characters before rendering. Keep intentional newlines, normalize tabs to spaces, and remove unnecessary ESC/control characters so data cannot corrupt the terminal layout.

## 4. Multi-Line Content Inside a Cell

A cell may contain notes, descriptions, addresses, or errors spanning multiple lines. A Spring Shell table formatter can turn that content into a `String[]` array, where each element is one line in the same cell.

Example data:

```java
String note = "Import started\n3 rows skipped\nCompleted with warnings";
```

When placed in a table, the content can appear across multiple lines within the same row:

```text
+------+----------+-----------------------------+
| ID   | STATUS   | NOTE                        |
+------+----------+-----------------------------+
| 101  | DONE     | Import started              |
|      |          | 3 rows skipped              |
|      |          | Completed with warnings     |
+------+----------+-----------------------------+
```

Other cells in the same row are sized to match the height of the tallest multi-line cell. As a result, the table can become taller than the number of records. This behavior is appropriate when content must be preserved, but avoid letting long description columns make tables span pages of terminal output.

### Normalizing Newlines

Data sources can use different line endings:

- `\n`: Unix/Linux/macOS.
- `\r\n`: Windows.
- `\r`: some legacy data or specialized systems.

Normalize to `\n` before splitting. Otherwise, a string containing `\r\n` can leave stray `\r` characters at the end of lines.

### Preserving or Collapsing Blank Lines?

The following two pieces of content do not necessarily have the same meaning:

```text
First line
Second line
```

and:

```text
First line

Second line
```

The second case has an intentional blank line. If the data is user-entered notes, keeping blank lines preserves formatting. If the data is logs or machine-generated text, collapsing consecutive blank lines into one can reduce table height.

## 5. Applying a Formatter to One Column with `CellMatchers`

Not every column needs the same rules. For instance, an ID should appear verbatim, a status column stays short, and a note column needs placeholders and multi-line formatting.

Example table setup:

```java
import org.springframework.shell.jline.tui.table.CellMatchers;
import org.springframework.shell.jline.tui.table.DelimiterTextWrapper;
import org.springframework.shell.jline.tui.table.Formatter;
import org.springframework.shell.jline.tui.table.Table;
import org.springframework.shell.jline.tui.table.TableBuilder;
import org.springframework.shell.jline.tui.table.TableModelBuilder;

TableModelBuilder<Object> model = new TableModelBuilder<>();
model.addRow()
        .addValue("ID")
        .addValue("STATUS")
        .addValue("NOTE");
model.addRow()
        .addValue("101")
        .addValue("DONE")
        .addValue("Import started\n3 rows skipped\nCompleted");
model.addRow()
        .addValue("102")
        .addValue("WAITING")
        .addValue(null);

TableBuilder builder = new TableBuilder(model.build());
builder.on(CellMatchers.column(2))
        .addFormatter(new SafeCellFormatter())
        .addWrapper(new DelimiterTextWrapper())
        .and();

Table table = builder.build();
String rendered = table.render(100);
```

`CellMatchers.column(2)` selects the `NOTE` column because column indices start at `0`. `SafeCellFormatter` converts `null` into a placeholder and splits multi-line strings. `DelimiterTextWrapper` wraps lines at word boundaries when needed.

Common matchers:

| Matcher | Scope |
|---|---|
| `CellMatchers.table()` | All cells |
| `CellMatchers.column(2)` | Every cell in the third column |
| `CellMatchers.row(1)` | Every cell in the second row |
| `CellMatchers.at(1, 2)` | Single cell at row 1, column 2 |
| `CellMatchers.ofType(String.class)` | Cells whose values are of type `String` |

Choose the narrowest matcher that satisfies your goal so the formatter does not accidentally alter columns with different data rules.

## 6. Wrapping Long Text at Word Boundaries

For natural-language descriptions containing spaces, wrapping is usually easier to read than truncation. Spring Shell provides `DelimiterTextWrapper`, which wraps at spaces by default.

Example long content:

```text
The import process validates every customer record before writing the result to the database.
```

If the column width is 30 characters, the text can be split into shorter lines at word boundaries instead of cutting mid-word.

`TextWrapper.wrap(String[] original, int columnWidth)` receives the formatted lines and the column width. Per the API contract, each resulting line must have length equal to `columnWidth`; the wrapper may return more lines than the input when wrapping.

```java
builder.on(CellMatchers.column(2))
        .addWrapper(new DelimiterTextWrapper())
        .and();
```

For text using a delimiter other than space, you can instantiate `DelimiterTextWrapper` with the appropriate delimiter. However, avoid picking an arbitrary delimiter if it can appear inside the data and alter meaning.

## 7. Handling Long Strings Without Natural Break Points

`DelimiterTextWrapper` works well for prose with spaces. However, a string such as a URL, hash, UUID, transaction ID, or long path may contain no spaces. Without break points, the column can become unusually wide or hard to read.

Example:

```text
https://storage.example.com/archive/2026/11/customer-export-very-long-file-name.csv
```

There are three main strategies:

| Strategy | Usage | Best when |
|---|---|---|
| Delimiter wrapping | Split text at spaces or a chosen delimiter | Descriptions, notes, addresses |
| Token breaking | Split a long token into segments | Hashes, paths, technical strings readable in chunks |
| Truncation with indicator | Keep the prefix and append `...` | Summary tables must stay compact; full value is viewable separately |

Do not silently cut off the end of an ID or URL if users need to copy the exact value. If you truncate, provide a detail command or a way to retrieve the full value.

### Constraining Column Width

`AbsoluteWidthSizeConstraints` applies a fixed width to a cell. Combine it with a wrapper to ensure content does not over-expand the column.

```java
import org.springframework.shell.jline.tui.table.AbsoluteWidthSizeConstraints;

builder.on(CellMatchers.column(2))
        .addSizer(new AbsoluteWidthSizeConstraints(24))
        .addWrapper(new DelimiterTextWrapper())
        .and();
```

The width `24` is an example. Account for the total width of all columns, borders, and spacing so it does not exceed the terminal. If the sum of minimum column sizes exceeds the terminal width, the table can still overflow horizontally.

### Simple Truncating Wrapper for ASCII Data

For technical codes consisting strictly of ASCII, you can build a wrapper that truncates strings and appends `...`. This example is for ASCII only because it uses `String.length()` as width; do not use it directly for Vietnamese, CJK, or emoji.

```java
import java.util.Arrays;

import org.springframework.shell.jline.tui.table.TextWrapper;

public class AsciiEllipsisWrapper implements TextWrapper {

    @Override
    public String[] wrap(String[] original, int columnWidth) {
        return Arrays.stream(original)
                .map(line -> fitAscii(line, columnWidth))
                .toArray(String[]::new);
    }

    private String fitAscii(String value, int width) {
        if (width <= 0) {
            return "";
        }

        String result = value;
        if (result.length() > width) {
            result = width <= 3
                    ? ".".repeat(width)
                    : result.substring(0, width - 3) + "...";
        }

        return result + " ".repeat(width - result.length());
    }
}
```

Applying the wrapper:

```java
builder.on(CellMatchers.column(0))
        .addSizer(new AbsoluteWidthSizeConstraints(12))
        .addWrapper(new AsciiEllipsisWrapper())
        .and();
```

This is an option for ASCII code columns that need compact display. If values contain multilingual content, you need a wrapper that measures in terminal columns and does not split inside a grapheme cluster.

## 8. Distinguishing Wrap and Truncate

Wrapping and truncating serve two different goals:

- **Wrap:** preserves all content, increasing the number of lines in the cell.
- **Truncate:** reduces displayed characters, keeping the table compact at the cost of omitting full content from the cell.

| Data type | Recommended choice | Reason |
|---|---|---|
| Product description | Wrap | Users need to read the full content |
| Error notes | Wrap, with a line limit | Preserves diagnostics while avoiding overly tall tables |
| UUID | Truncate or break token | Long value with few break points |
| URL | Truncate in table, view full in detail command | Preserves layout without losing access |
| Hash | Show prefix and suffix | Easy to distinguish values while keeping start/end recognizable |
| Large JSON/XML | Show summary or line count | Tables are poorly suited to large payloads |

If you must limit cell height, make the omission clear and display an ellipsis `…` or an indicator like `(more)` so users know more content exists. Never silently drop trailing lines.

## 9. Alignment and Height of Multi-Line Cells

After the formatter and wrapper produce lines, the aligner determines how they are positioned. Spring Shell supports horizontal alignment (left, center, right) and vertical alignment (top, middle, bottom).

Common guidelines:

- Text and descriptions: left-align.
- Quantities and monetary values: right-align for easy comparison.
- Short statuses: center-align if the table has multiple status columns.
- Multi-line content: usually top-align vertically so the first line starts at the same position.

Avoid centering long descriptive paragraphs. When cells span multiple lines, vertical top alignment helps readers compare the first line across rows more easily.

If using `SimpleVerticalAligner` or `SimpleHorizontalAligner`, apply them via `CellMatcher` on the appropriate column and inspect the result after the wrapper generates lines. Formatter, sizer, wrapper, and aligner interact; changing their order or strategies can alter the outcome.

## 10. Measuring Unicode Display Width

Do not use `String.length()` to determine column widths for multilingual text. Java counts UTF-16 code units, whereas terminals render by column count.

Examples:

| String | Characteristics |
|---|---|
| `ABC` | 3 ASCII characters, typically occupies 3 columns |
| `Tiếng Việt` | Contains accented characters and Unicode combining marks; code unit count does not always equal display columns |
| `你好` | Each CJK character typically occupies 2 terminal columns |
| `😀` | Emoji typically occupies 2 columns, depending on terminal/font |
| `é` | Letter `e` with combining acute accent can span multiple code points while rendering as one grapheme |

JLine provides `WCWidth` to compute the display width of a Unicode code point. JLine also offers APIs to measure `AttributedString` width in terminal columns. For complex sequences such as ZWJ emoji, flags, or combining characters, measure by grapheme cluster instead of slicing arbitrarily by `char` or code point.

Example measuring a string's display width with JLine:

```java
import org.jline.utils.AttributedString;

String text = "Xin chào 你好 😀";
int terminalColumns = new AttributedString(text).columnLength();
System.out.println("Display width: " + terminalColumns);
```

If you implement a custom Unicode wrapper:

- Use JLine's display width API instead of `String.length()`.
- Do not split inside a surrogate pair.
- Do not split inside a grapheme cluster or combined emoji sequence.
- Account for tabs, control characters, and ANSI style sequences before measuring.
- Test on actual target terminals/fonts because emoji and East Asian Ambiguous widths can vary by environment.

## 11. Sanitizing Content Before Adding to a Table

Cell data can come from imported files, external APIs, logs, or user input. Never assume the content is always safe plain text.

Before rendering, consider:

- Normalizing line endings.
- Converting tabs to spaces to avoid depending on terminal tab stops.
- Stripping disallowed ESC and control characters.
- Limiting line count or total length for untrusted data.
- Avoiding raw rendering of user-supplied ANSI sequences unless intended.
- Masking sensitive data such as tokens, passwords, emails, or personal information per application policy.

A cell containing terminal control characters can change colors, move the cursor, or erase content unexpectedly. A table must never become a channel for executing terminal escape sequences from external data.

## 12. Choosing `AutoSizeConstraints`, `NoWrapSizeConstraints`, or Fixed Width

Spring Shell provides several width calculation strategies:

| Sizer | Characteristics | Use case |
|---|---|---|
| `AutoSizeConstraints` | Computes width range from content and space boundaries | General tables where content can wrap |
| `NoWrapSizeConstraints` | Uses the longest line length as width requirement | Tables that must keep lines unbroken in wide terminals |
| `AbsoluteWidthSizeConstraints` | Forces a fixed width | Columns with explicit bounds, paired with a wrapper |
| `KeyValueSizeConstraints` | Optimized for key-value layouts | Configuration or property tables |

`NoWrapSizeConstraints` can make a column very wide if data contains a single long string. Avoid it for free-form text or unbounded external data.

When using a fixed width, pair it with a suitable wrapper. The sizer determines the dimension; the wrapper fits content into that dimension by wrapping or cropping.

## 13. Testing Edge-Case Data

A table should only be shipped after testing data shapes that can break its layout.

| Case | Test input | Expected verification |
|---|---|---|
| Null | `null` | Displays the defined placeholder |
| Empty | `""` | Distinguished from null if required by business rules |
| Blank | `"   "` | Does not produce confusing empty space |
| Single line | `"Ready"` | Aligned properly |
| Multi-line | `"First\nSecond"` | Lines stay inside the same cell |
| Middle blank line | `"First\n\nThird"` | Clear preserve/collapse policy applied |
| CRLF | `"First\r\nSecond"` | No trailing `\r` remains |
| Tab | `"A\tB"` | Consistent spacing in output |
| Long text with spaces | A long description | Wraps without breaking mid-word |
| Long token without spaces | UUID/hash/URL | Does not unexpectedly overflow table |
| Unicode | Vietnamese, CJK, emoji | Columns align by display width |
| ANSI/control | String with ESC | Does not alter terminal state unexpectedly |
| Overly long line | Thousands of characters | Explicitly bounded or truncated |

In addition to unit testing formatters and wrappers, render the table at multiple widths such as 60, 80, and 120 columns. Test single-row, empty-data, and multi-row cases with varying cell heights.

## 14. Common Errors

| Symptom | Cause | Fix |
|---|---|---|
| Null cell prints `null` or throws a formatting error | No rule defined for representing null | Use a formatter returning a clear placeholder |
| Null and empty look identical | Every value is converted to an empty string | Define separate placeholders for each state |
| Trailing empty line disappears | Splitting on newline drops trailing empty elements | Use `split("\\n", -1)` if preservation is needed |
| Multi-line content makes rows too tall | No limit on line count or length | Cap lines and provide a detail command |
| Unusually wide column | Data contains long tokens without delimiters or uses `NoWrapSizeConstraints` | Set a fixed width and choose an appropriate wrapper |
| URL cut awkwardly mid-character | Truncation has no visual indicator | Append `...` and keep a detail command for the full value |
| Vietnamese or CJK columns misalign | Width calculated with `String.length()` | Use JLine display width and test in real terminals |
| Emoji split in half | String sliced by UTF-16 index | Slice by grapheme cluster |
| Tabs break table alignment | Raw tabs left in cell content | Normalize tabs to spaces |
| ESC changes style or moves cursor | Raw control sequences rendered from data | Strip disallowed control characters |
| Table overflows terminal despite capping one column | Total width of all columns and borders exceeds terminal | Budget widths across the whole table |

## 15. Pre-Render Cell Handling Checklist

- [ ] Defined distinct displays for `null`, empty, and blank.
- [ ] Normalized `\r\n`, `\r`, `\n`, and tabs.
- [ ] Decided whether to preserve or collapse blank lines.
- [ ] Used `Formatter` when converting values to multiple lines or placeholders.
- [ ] Selected `CellMatcher` with the right column/row/cell scope.
- [ ] Used wrapping for descriptions and indicated truncation where compact tables are needed.
- [ ] Handled long tokens without spaces.
- [ ] Chosen `SizeConstraints` suited to terminal width.
- [ ] Avoided using `String.length()` as display width for Unicode.
- [ ] Avoided splitting inside surrogate pairs or grapheme clusters.
- [ ] Stripped unwanted ANSI/control characters from external data.
- [ ] Provided a way to inspect full values when cells are truncated.
- [ ] Tested across multiple terminal widths and edge-case inputs.

## References

1. [Spring Shell 4 – `Table` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/Table.html) – pipeline for formatting, size constraints, wrapping, and alignment.
2. [Spring Shell 4 – `TableBuilder` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableBuilder.html) – configuring formatters, sizers, wrappers, and aligners via cell matchers.
3. [Spring Shell 4 – `DefaultFormatter` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/DefaultFormatter.html) – `toString()` and splitting content on newlines.
4. [Spring Shell 4 – `TextWrapper` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TextWrapper.html) – wrapping contract by column width.
5. [Spring Shell 4 – `TableModel` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/jline/tui/table/TableModel.html) – data model and nullable cell values.
6. [JLine 3 – Unicode and display width](https://jline.org/versions/3.x/docs/advanced/attributed-strings/) – attributed text, display width, and terminal colors.
7. [JLine – Unicode Support](https://jline.org/docs/advanced/unicode-support/) – Unicode width, East Asian characters, emoji, and fallbacks.

A readable table requires preparing data before calculating dimensions: define placeholders for missing cells, preserve or normalize newlines, wrap natural text, and intentionally constrain long strings. For Unicode content, measure in terminal columns rather than Java code units. Always provide a path to the full value whenever the table displays a shortened summary.
