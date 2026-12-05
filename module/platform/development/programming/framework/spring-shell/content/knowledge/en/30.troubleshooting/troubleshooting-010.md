# Tables, Unicode, or Colors Render Incorrectly

## 1. Identify the Layer Causing the Issue

When Spring Shell output has misaligned columns, garbled Vietnamese diacritics, square replacement boxes, or raw color codes like `\u001B[31m`, the cause can reside in several different layers:

1. **Data:** the string was already corrupted before reaching the terminal, for instance by reading a file with the wrong charset or data already containing `�`.
2. **Encoding:** the JVM, JLine, pipe, or terminal disagree on charset when writing and reading bytes.
3. **Font and Unicode:** the font lacks required glyphs, or the terminal renders characters with a different display width than the program calculated.
4. **Terminal size:** the table is rendered for a width different from the actual column count, or long content fails to wrap properly.
5. **Terminal capability:** JLine detects the terminal as `dumb`, fails to detect color support, or lacks ANSI/Unicode box-drawing support.
6. **Theme and styling:** Spring Shell emits colors or decorative symbols unsuitable for the terminal, pipe, or test environment.

Do not modify source data just because the screen displays incorrectly. First determine whether the string is corrupted inside the application or only during terminal rendering.

## 2. Run a Minimal Test

Run the same command in three environments: the OS terminal, the IDE integrated terminal, and output redirected to a file. If only one environment fails, the problem almost certainly lies in that environment's terminal, font, encoding, or redirection handling.

Use a test string containing Vietnamese, combining marks, CJK characters, box drawing, and emoji:

~~~text
Vietnamese: Đặng Thị Hương — accented Vietnamese test.
Unicode: é / é / 中文 / 日本語 / 한국어 / 😀
Box drawing: ┌────────┬──────────┐
             │ Code   │ Status   │
             └────────┴──────────┘
~~~

The two sequences `é` and `é` look nearly identical yet can have different Unicode representations: precomposed `é` versus `e` plus a combining acute accent. If one renders poorly while the other renders fine, check Unicode normalization and fonts.

Record the symptoms:

- Vietnamese diacritics turn into `?` or `�`: check charset and data.
- Text is correct but table borders misalign: check display width and column calculation.
- Emoji or CJK characters push columns right: check double-width handling and fonts.
- Characters `┌`, `─`, `│` turn into boxes: the font or terminal lacks glyphs.
- Sequences `\u001B[` or `[31m` appear in output: ANSI escape sequences are not processed by the terminal or are being written to a file.
- Colors disappear while text stays intact: check capabilities, theme, and redirection mode.

## 3. Inspect the Terminal Spring Shell Uses

Spring Shell 3.4 uses JLine to manage the terminal. In the new annotation model, retrieve the terminal via `CommandContext.getTerminal()`. You can add a short diagnostic command to print the terminal type, dimensions, charset, and color count detected by JLine.

~~~java
import org.jline.terminal.Terminal;
import org.jline.utils.InfoCmp.Capability;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class DiagnosticsCommands {

    private final Terminal terminal;

    public DiagnosticsCommands(Terminal terminal) {
        this.terminal = terminal;
    }

    @ShellMethod(key = "diagnostics terminal", value = "Display terminal information")
    public String terminalInfo() {
        Integer colors = terminal.getNumericCapability(Capability.max_colors);

        return "type=" + terminal.getType()
                + ", columns=" + terminal.getColumns()
                + ", rows=" + terminal.getRows()
                + ", encoding=" + terminal.encoding()
                + ", inputEncoding=" + terminal.inputEncoding()
                + ", outputEncoding=" + terminal.outputEncoding()
                + ", maxColors=" + colors;
    }
}
~~~

This example uses Spring Shell 3.4's legacy `@ShellComponent`/`@ShellMethod` and injects the JLine-managed `org.jline.terminal.Terminal`. If using the new annotation model, retrieve the terminal via `CommandContext.getTerminal()` and enable command registration according to that model's configuration.

Interpret the output as follows:

- `type=dumb` or a minimal terminal type: do not expect cursor control, box drawing, or advanced colors to work fully.
- `columns` is 0 or an unreasonable value: the terminal is not reporting reliable dimensions; the table renderer may fall back to a default width or miscalculate.
- `outputEncoding` is not UTF-8 while data and terminal use UTF-8: investigate the output encoding path.
- `maxColors` is `null` or small: JLine did not detect color capability; use monochrome output or check terminal type/provider.

These values reflect how JLine sees the terminal; they do not prove the active font contains every glyph or that every terminal emulator renders all characters identically.

## 4. Fix Garbled Vietnamese Diacritics or Strange Characters

### 4.1. Locate Where Data Became Corrupted

Compare the string at three points:

1. Immediately after reading from resources, database, or files.
2. Right before the command returns or writes to the terminal.
3. On screen or inside a redirected output file.

If the string already contains `�` or `?` at step 1, corruption occurred while reading or storing data. Switching the terminal to UTF-8 cannot recover bytes already decoded incorrectly. Identify the data source's true charset and decode properly.

If the Java string is intact yet the screen is wrong, check `Terminal.outputEncoding()`, console encoding, and font. If redirecting to a file works while the terminal fails, focus on the terminal emulator and font. If the terminal looks right while the redirected file is garbled, inspect the stream encoding used for redirection or the tool opening the file.

### 4.2. Use UTF-8 Consistently

For text files managed by the application, specify UTF-8 explicitly rather than relying on the host's default charset:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

Path path = Path.of("input.txt");
Path outputPath = Path.of("output.txt");
String content = Files.readString(path, StandardCharsets.UTF_8);
Files.writeString(outputPath, content, StandardCharsets.UTF_8);
~~~

This snippet applies to files defined as UTF-8. If an input file uses another encoding, configure the charset matching the file format instead of blindly forcing everything to UTF-8.

JLine lets you configure encoding when building a terminal with `TerminalBuilder.encoding("UTF-8")`, as well as separate input and output encodings. However, Spring Shell already manages the application's terminal; do not create a second terminal inside a command just to change encoding. Check the application's terminal/provider configuration and ensure Java runtime, console, and terminal emulator agree.

With JLine 3, stream-related system properties can be used when configuring the JLine-created terminal:

~~~bash
java -Dorg.jline.terminal.stdout.encoding=UTF-8 -jar build-cli.jar
~~~

Property names and applicability depend on the JLine version pulled in by Spring Shell. Confirm `outputEncoding()` after running; do not add this property if the terminal already reports UTF-8 and rendering still fails in fonts or the renderer.

### 4.3. Check the Windows Console

On Windows, run the same application in Windows Terminal or a modern terminal before concluding Java code is wrong. On older console hosts, the active code page may not be UTF-8. Check with:

~~~powershell
chcp
~~~

If an older environment uses an unsuitable code page, try switching the current session to UTF-8:

~~~powershell
chcp 65001
java -jar .\build-cli.jar diagnostics terminal
~~~

`chcp 65001` changes the current console's code page; it does not repair already corrupted data or add missing font glyphs. PowerShell 7 and Windows Terminal generally handle Unicode better than legacy hosts, though you should still verify the active terminal provider and font.

## 5. Normalize Unicode When Data Uses Combining Forms

Unicode allows a visible character to be represented either by a precomposed code point or by multiple combining code points. For example, `é` can be U+00E9 or `e` + U+0301. Two strings can look identical yet compare unequal via `String.equals()`.

If business requirements call for canonical display or comparison, normalize with NFC:

~~~java
import java.text.Normalizer;

String displayValue = Normalizer.normalize(input, Normalizer.Form.NFC);
~~~

Normalize only at appropriate boundaries. Do not arbitrarily normalize keys, file paths, digital signatures, tokens, or data whose source format requires exact byte/code-point preservation. For user data, normalization rules should be consistent across storage, comparison, and display.

## 6. Distinguish Character Count from Display Column Count

A frequent cause of misaligned tables is using `String.length()` to compute padding spaces. Java's length counts UTF-16 code units, not terminal cells.

| Content | Display Behavior |
|---|---|
| `ABC` | Usually occupies 3 columns. |
| `Đặng` | Code unit count and terminal width vary by character/font; diacritics do not necessarily take an extra cell. |
| `中文` | Each character usually occupies 2 terminal columns. |
| `e` + combining mark | May consist of multiple code points yet render as a single grapheme. |
| `😀` | Usually occupies 2 columns. |
| Emoji with skin tone or ZWJ | May consist of multiple code points yet render as a single grapheme cluster. |

The following example does not align Unicode columns reliably:

~~~java
String value = "中文";
int padding = 12 - value.length();
String cell = value + " ".repeat(Math.max(0, padding));
~~~

`value.length()` does not tell you how many cells the terminal used to draw the string. JLine provides display-width utilities such as `WCWidth` in corresponding versions. When writing a custom table renderer, use a width-aware algorithm accounting for wide characters, combining marks, and graphemes; never sum raw UTF-16 code units.

With Spring Shell's `TableBuilder`, let the library handle sizing, wrapping, and alignment rather than padding spaces manually inside each cell. Even so, if data includes emoji, CJK, combining marks, or unusual terminal fonts, verify rendering on the target terminal.

## 7. Check Fonts and Box-Drawing Characters

A terminal emulator can draw a glyph only if the active font includes it. If `┌`, `─`, `┬`, `│`, `└`, or emoji turn into squares:

1. Choose a monospace font with Unicode box-drawing and target language support.
2. Check your terminal emulator's font fallback settings.
3. Run the section 2 test string in another terminal.
4. Test a table with ASCII borders to verify the issue is limited to decorative glyphs.
5. Avoid relying on emoji as mandatory status indicators; provide text such as `OK`, `WARN`, `ERROR`.

Unicode characters are not guaranteed to have the same shape or width across all fonts. Emoji may also render from a separate color font with a different width or height than the primary monospace font.

## 8. Use TableBuilder and Choose an Appropriate Border

Spring Shell 3.4 provides table APIs in `org.springframework.shell.table`. `ArrayTableModel` holds row data; `TableBuilder` configures borders and returns a `Table`; `Table.render(width)` formats output for the given width.

~~~java
import org.jline.terminal.Terminal;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.table.ArrayTableModel;
import org.springframework.shell.table.BorderStyle;
import org.springframework.shell.table.Table;
import org.springframework.shell.table.TableBuilder;

@ShellComponent
public class ProjectCommands {

    private final Terminal terminal;

    public ProjectCommands(Terminal terminal) {
        this.terminal = terminal;
    }

    @ShellMethod(key = "project list", value = "List projects")
    public String list() {
        Object[][] rows = {
                { "ID", "Name", "Status" },
                { "P-001", "Accounting Project", "Running" },
                { "P-002", "Information Portal", "Paused" }
        };

        Table table = new TableBuilder(new ArrayTableModel(rows))
                .addHeaderBorder(BorderStyle.oldschool)
                .build();

        int width = terminal.getColumns() > 0 ? terminal.getColumns() : 80;
        return table.render(width);
    }
}
~~~

This example uses `BorderStyle.oldschool`, which relies solely on basic ASCII characters. It is a safe choice when Unicode box drawing is absent from fonts or terminals. If the environment supports Unicode reliably, you can switch to `BorderStyle.fancy_light` or `BorderStyle.fancy_double`.

Common border styles:

| BorderStyle | Characteristics | When to Use |
|---|---|---|
| `oldschool` | Plain ASCII characters such as `+`, `-`, `|` | Need compatibility with older terminals or limited fonts. |
| `fancy_light` | Thin Unicode borders | Terminal has a font supporting box drawing. |
| `fancy_heavy` | Thick Unicode borders | Terminal renders heavy line glyphs cleanly. |
| `fancy_double` | Double-line Unicode borders | Need clear section separation with a compatible font. |
| `air` | Uses whitespace to separate columns | Want a lightweight table with minimal decoration. |

If switching from `fancy_light` to `oldschool` straightens the table, the issue likely involves glyphs or character width. If it still misaligns, inspect terminal width, long values, wrapping, and column alignment rules.

## 9. Handle Overflowing or Miswrapped Tables

By default `TableBuilder` tries to use available space and may wrap content on whitespace. A long unspaced string—such as a URL, hash, token, or file path—may not wrap the way users expect.

Check in order:

1. Read `terminal.getColumns()` and compare it with the actual window width.
2. Re-render the table at a smaller width to confirm dependency on terminal size.
3. Truncate columns containing IDs, hashes, or paths; show full details in a dedicated command.
4. Avoid placing entire JSON payloads or exception messages inside a single cell.
5. Choose fewer columns or switch to a key-value layout on narrow screens.
6. Re-test after resizing the terminal.

Example layout suited for narrow screens:

~~~text
ID: P-001
Name: Accounting Project
Status: Running
Owner: finance-team
~~~

Not all data belongs in a table. On small screens or with many fields, a key-value layout can be much easier to read and more resilient.

## 10. Check Colors and ANSI Capabilities

JLine uses terminal type and terminfo data to decide which terminal features are supported. Minimal terminals do not support cursor control or color; `dumb-color` may support basic colors without supporting other features.

You can check color capability via the terminal:

~~~java
import org.jline.terminal.Terminal;
import org.jline.utils.InfoCmp.Capability;

private boolean supportsColor(Terminal terminal) {
    Integer colors = terminal.getNumericCapability(Capability.max_colors);
    return colors != null && colors > 0;
}
~~~

If no capability is reported or the value is 0, choose uncolored output. Do not simply check whether `TERM` contains `xterm` and assume true color is supported. `TERM`, `COLORTERM`, the terminal provider, and emulator configuration all affect capability detection.

Common color levels:

| Capability | Meaning |
|---|---|
| 0 or unknown | Do not rely on color. |
| 8/16 colors | Basic palette. |
| 256 colors | Extended palette. |
| 24-bit/true color | Full RGB color if terminal and output path support it. |

If the application emits raw ANSI escape sequences directly, check terminal capabilities and provide a plain-text fallback. Never inject ANSI codes into JSON, CSV, or redirected machine-readable output.

## 11. Use a Colorless Theme When Stable Output Is Required

Spring Shell includes a theming framework combining styles and figures. The default theme may use colors and Unicode symbols for messages, statuses, or terminal components. The `dump` theme targets plain output without color styling and limits special symbols.

To test colorless output, configure:

~~~properties
spring.shell.theme.name=dump
~~~

This can be placed in `application.properties` or passed at launch:

~~~bash
java -jar build-cli.jar --spring.shell.theme.name=dump
~~~

If color or symbol glitches disappear under the `dump` theme, inspect the default theme, font, and terminal capabilities. The `dump` theme is a useful fallback for limited terminals, logs, or environments needing clean readable output.

Do not treat the `dump` theme as a charset fix. It strips colors and some decorative glyphs, but it cannot repair improperly decoded strings.

## 12. Colors Printed as Escape Codes or Lost on Redirection

ANSI codes typically begin with `ESC [` followed by parameters and a terminator character. Terminals interpret them as control sequences; plain text files simply store those raw bytes/characters.

Example when output is redirected:

~~~bash
java -jar build-cli.jar project list > result.txt
~~~

If `result.txt` contains sequences like `\u001B[0m`, colors were not stripped before writing to the file. For script-oriented output, choose a plain theme or configure the application to disable styling when not running in an interactive terminal.

The `NO_COLOR` environment variable is a community convention allowing users to request uncolored output. Not every library version honors this variable automatically. If your application manages styles itself, inspect `NO_COLOR` and disable color whenever it is non-empty. In Spring Shell, you can configure the `dump` theme in environments needing monochrome output.

In JLine, `TERM=dumb` represents a minimal terminal. Do not force `TERM=xterm-256color` just to compel color output when the real terminal lacks support; advertising false capabilities can break cursor control and other escape sequences.

## 13. Distinguish Terminal Bugs from Application Table Bugs

| Symptom | Check | Resolution |
|---|---|---|
| All Vietnamese diacritics are broken | Compare Java string and `outputEncoding()` | Fix source data charset or terminal output encoding. |
| Only a few glyphs turn into boxes | Try another font and terminal | Install/select a font with those glyphs or use ASCII fallback. |
| Table misaligns with CJK/emoji | Compare with ASCII content, check display width | Use a Unicode-aware renderer, drop emoji, or shorten cells. |
| Table overflows screen | Check `getColumns()` and long values | Render to actual width, wrap/truncate, or switch to key-value. |
| Table breaks after resize | Check terminal dimensions after resize | Re-render using the updated dimensions. |
| ANSI codes appear in files | Redirect output and inspect theme/style | Disable color for non-interactive output. |
| Color missing in IDE yet works externally | Compare terminal type/capabilities | Use an ANSI-capable terminal emulator or monochrome fallback. |
| Background/text colors hard to read | Check theme and light/dark background | Pick a high-contrast palette and never rely on color alone for state. |
| Table wrapping tests vary by machine | Check test terminal width | Pin `spring.shell.test.terminal-width` and height. |

## 14. Testing Terminal Size and Unicode

Spring Shell test support lets you configure simulated terminal dimensions. By default the test terminal is 80 columns wide and 24 rows high. You can set custom dimensions to test wrapping and table layout.

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest(terminalWidth = 120, terminalHeight = 40)
class ProjectTableTests {

    @Test
    void rendersProjectTableAtWideTerminal() {
        // Invoke project list command and assert important columns.
    }
}
~~~

Or set properties:

~~~java
@ShellTest(properties = {
        "spring.shell.test.terminal-width=60",
        "spring.shell.test.terminal-height=20"
})
class NarrowTerminalTests {
}
~~~

Test with at least two widths: a narrow terminal and a wide terminal. For Unicode content, test Vietnamese, CJK, combining marks, and long strings without spaces. Do not assert only the output's character count; verify content and line wrapping against the simulated screen.

Simulated terminal tests do not replace checking fonts and encodings in real terminals. Add manual smoke tests on Windows Terminal, Linux/macOS terminals, or the actual terminal emulators your target users run.

## 15. Step-by-Step Diagnostic Workflow

1. Run the terminal diagnostic command and record `type`, `columns`, `rows`, `encoding`, `outputEncoding`, and `maxColors`.
2. Print the Unicode and box-drawing test string.
3. Compare output across a real terminal, IDE console, and redirected file.
4. If Java strings are already corrupted, fix source reading/decoding.
5. If data is intact yet diacritics break, check UTF-8 and fonts.
6. If only table columns misalign, inspect width, wrapping, and double-width characters.
7. If only borders break, try `BorderStyle.oldschool`.
8. If colors are broken, check capabilities and try `spring.shell.theme.name=dump`.
9. If raw ANSI codes print out, disable styling for redirected output or choose a monochrome theme.
10. Add tests across multiple terminal widths and re-verify in deployment environments.

## 16. Pre-Release Checklist

- [ ] Text data is read and written using an explicit charset.
- [ ] Terminal output encoding matches the terminal emulator.
- [ ] Font supports Vietnamese, box drawing, and all displayed symbols.
- [ ] Tables do not use `String.length()` to pad Unicode columns.
- [ ] Renderer uses actual terminal width or a sensible fallback.
- [ ] Long fields have wrapping, truncation, or key-value fallback rules.
- [ ] ASCII border fallback exists for environments missing Unicode glyphs.
- [ ] Color is used only when terminal capabilities support it.
- [ ] Plain-text fallback or `dump` theme exists for colorless output.
- [ ] ANSI escape sequences never leak into JSON, CSV, or machine-readable files.
- [ ] Tests cover narrow/wide terminals and Unicode payloads.
- [ ] Smoke-tested on target terminal emulators and operating systems.

## Conclusion

Misrendered tables, Unicode, and colors usually stem from mismatches across data, charsets, fonts, terminal cell widths, terminal capabilities, and themes. Start with a JLine diagnostic command, verify strings are intact before rendering, use `TableBuilder` instead of character-count padding, pick `oldschool` when Unicode glyphs are missing, and use the `dump` theme when monochrome output is needed. Finally, test at multiple terminal widths and inside the real terminal emulators your users rely on.

## References

- [Spring Shell 3.4 – Theming and Styling](https://docs.spring.io/spring-shell/reference/3.4/customization/styling.html)
- [Spring Shell 3.4 API – TableBuilder](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/table/TableBuilder.html)
- [Spring Shell 3.4 API – BorderStyle](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/table/BorderStyle.html)
- [Spring Shell 3.4 API – Table](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/table/Table.html)
- [Spring Shell 3.4 – Test Terminal Settings](https://docs.spring.io/spring-shell/reference/3.4/testing/settings.html)
- [JLine 3 – Terminal](https://jline.org/versions/3.x/docs/terminal/)
- [JLine 3 – Troubleshooting](https://jline.org/versions/3.x/docs/troubleshooting/)
- [JLine – Unicode Support](https://jline.org/docs/advanced/unicode-support/)
