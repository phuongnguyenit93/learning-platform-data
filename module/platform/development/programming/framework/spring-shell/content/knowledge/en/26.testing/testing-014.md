# Normalizing ANSI Colors, Screen Dimensions, and Volatile Data

Testing CLI applications runs into a recurring problem: the same content can be written to a terminal in several different ways. A terminal may emit ANSI sequences to add color, move the cursor, or clear lines. Operating systems use different newline characters. Terminal width and height cause tables to wrap or truncate. Timestamps, identifiers, data ordering, and temporary paths can also vary across runs.

If you compare raw output strings byte-for-byte, tests become brittle and fail even when what the user sees is right. Conversely, if you normalize too aggressively, tests can miss broken column alignment, missing colors, misplaced text, or truncated output. Pick the normalization level matching what you are verifying.

Spring Shell 3.3 provides test support with an emulated terminal of configurable dimensions. `@ShellTest` lets you configure width and height; `ShellTestClient` runs commands; `ShellScreen.lines()` returns the visible lines. JLine provides `AttributedString` to parse or strip ANSI codes and measure display width in columns.

After this lesson, you will be able to:

- Distinguish plain text content, ANSI styles, and screen control sequences.
- Normalize ANSI sequences and newlines when testing plain text content.
- Preserve layout information when testing tables and column alignment.
- Configure the emulated terminal with fixed width and height.
- Test output on narrow, wide, and short terminals.
- Measure Unicode display width in terminal columns.
- Fix timestamps, IDs, data ordering, locales, and paths.
- Avoid flaky tests caused by asynchronous tasks and overly brittle snapshots.

> Examples use Spring Shell 3.3.x, JLine 3.x, JUnit Jupiter, and AssertJ. APIs such as `@ShellTest.terminalWidth`, `terminalHeight`, and `ShellScreen.lines()` reflect Spring Shell 3.3.0 Javadocs.

## 1. Why Does CLI Output Vary Across Runs?

A command might return text:

~~~text
Order 1024 has been created.
~~~

Yet the string written to the terminal may include color codes:

~~~text
\u001B[32mOrder 1024 has been created.\u001B[0m
~~~

On the terminal, users simply see a green message. In test data, the string includes control characters starting with ESC. If a test compares against an uncolored string, a byte-for-byte comparison fails.

Beyond ANSI, output is affected by:

| Source of Volatility | How It Manifests in Tests |
|---|---|
| ANSI color codes | Strings contain ESC, CSI, and style reset codes |
| Cursor controls | Strings contain cursor moves, line erasures, or screen clears |
| Operating system | `\n` vs `\r\n` differences |
| Terminal dimensions | Tables wrap, columns truncate, or lists clip |
| Unicode | A single character can span one or two display columns |
| Time | Timestamps change on every execution |
| Random IDs | UUIDs or generated reference codes vary |
| Collection ordering | Output lines shift positions |
| Locale/timezone | Dates, times, decimal separators, and month names vary |
| Paths/environment | Temporary directories or environment variables differ |
| Asynchrony | Test reads screen before final output finishes rendering |

The goal is making tests sensitive only to meaningful differences. Content tests should ignore color codes; color tests should assert on styles; layout tests must preserve whitespace and terminal dimensions.

~~~mermaid
flowchart TD
    A[Raw terminal output] --> B{What is under test?}
    B -->|Content| C[Strip ANSI and normalize newlines]
    B -->|Colors| D[Parse into AttributedString]
    B -->|Layout / interaction| E[Read visible screen from emulator]
    C --> F[Assert stable text and data]
    D --> G[Assert text and style]
    E --> H[Assert rows, columns, width, and height]
~~~

## 2. Distinguishing ANSI Styles from Screen Controls

ANSI codes do more than color text. Control sequences fall into two groups:

- **Styling (SGR):** changes foreground color, background color, bold, italic, underline, or resets styling.
- **Terminal control:** moves the cursor, clears lines/screens, scrolls, toggles display modes, or switches to an alternate screen.

SGR examples:

~~~text
ESC[31m       Change foreground color to red
ESC[1m        Enable bold text
ESC[0m        Reset style
~~~

Positioning control examples:

~~~text
ESC[2K        Erase current line
ESC[1A        Move cursor up one line
ESC[2J        Clear screen
~~~

When asserting on final text content, you can strip ANSI codes and compare text. When testing interactive screens, do not blindly strip all escape sequences from raw output: cursor moves and line erasures determine how the screen is constructed. Inspect the screen after the terminal emulator processes it, such as via `ShellScreen.lines()`.

## 3. Normalizing ANSI with JLine

JLine provides `AttributedString.stripAnsi(String)` to remove ANSI escape sequences and return plain text. This is far safer than writing a naive regex matching only `ESC[...m` color codes, because output can contain many kinds of ANSI sequences.

Example:

~~~java
import org.jline.utils.AttributedString;

String raw = "\u001B[32mSaved successfully\u001B[0m";
String plain = AttributedString.stripAnsi(raw);
~~~

After normalization, `plain` contains:

~~~text
Saved successfully
~~~

You can extract a helper for tests:

~~~java
import org.jline.utils.AttributedString;

final class TerminalOutputNormalizer {

    private TerminalOutputNormalizer() {
    }

    static String stripAnsi(String output) {
        return AttributedString.stripAnsi(output);
    }
}
~~~

Test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;

class TerminalOutputNormalizerTest {

    @Test
    void removesAnsiStyleSequences() {
        String raw = "\u001B[31mERROR\u001B[0m: invalid data";

        assertThat(TerminalOutputNormalizer.stripAnsi(raw))
                .isEqualTo("ERROR: invalid data");
    }
}
~~~

Do not use this helper on raw output from a full-screen UI. When an application relies on cursor movement or screen redraws, read visible lines from the screen emulator after control sequences have been applied.

### Retaining Styles When Testing Colors

`AttributedString.fromAnsi(String)` parses an ANSI string into an `AttributedString`, preserving text and styles separately. `toString()` yields plain text; `styleAt(index)` inspects the style at a given character position.

~~~java
import org.jline.utils.AttributedString;

String raw = "\u001B[1;31mERROR\u001B[0m: unable to save";
AttributedString styled = AttributedString.fromAnsi(raw);

String text = styled.toString();
int columns = styled.columnLength();
~~~

Separate the two verification goals:

- Content check: confirm `text` carries the right message.
- Style check: confirm the style over `ERROR` has the intended color and attributes.

Never compare entire ANSI escape strings byte-for-byte. Terminals can encode equivalent styles differently or vary in 256-color/true-color support. When color is a product requirement, assert on parsed style attributes instead of locking tests to a specific raw escape sequence.

## 4. Normalizing Newlines and Whitespace

Windows typically uses `\r\n`; Unix-like systems use `\n`. Some legacy output or terminal controls also emit standalone `\r` to return to the start of a line. When testing plain text content, normalize newlines before comparing:

~~~java
static String normalizeNewlines(String text) {
    return text
            .replace("\r\n", "\n")
            .replace('\r', '\n');
}
~~~

If trailing spaces at the end of lines carry no semantic meaning, you can trim them during content comparison:

~~~java
import java.util.Arrays;
import java.util.List;

static List<String> normalizeContentLines(String raw) {
    String text = AttributedString.stripAnsi(raw)
            .replace("\r\n", "\n")
            .replace('\r', '\n');

    return Arrays.stream(text.split("\n", -1))
            .map(line -> line.replaceAll("[ \\t]+$", ""))
            .toList();
}
~~~

However, do not apply right-trimming to every test. In fixed-column tables, padding spaces are part of the layout. Stripping all trailing whitespace can hide width or column-alignment defects. Follow distinct strategies by goal:

| Goal | Normalization Strategy |
|---|---|
| Verifying wording/content | Strip ANSI, normalize newlines, optionally trim trailing whitespace |
| Verifying column/table alignment | Preserve whitespace, keep individual lines, and measure display width |
| Verifying full-screen redraws | Read screen lines after the terminal emulator processes control sequences |
| Verifying colors | Parse ANSI into attributed text and assert on styles separately |

Never collapse multiple lines into one string by stripping all whitespace. Doing so lets misaligned tables pass silently.

## 5. Fixing Terminal Dimensions with @ShellTest

Spring Shell 3.3 test support emulates a terminal with default dimensions of 80 columns wide by 24 rows tall. You can change these with two properties:

- `spring.shell.test.terminal-width`
- `spring.shell.test.terminal-height`

Or configure them directly on `@ShellTest`:

~~~java
@ShellTest(terminalWidth = 120, terminalHeight = 40)
class WideTerminalTest {
}
~~~

Example test for a narrow terminal:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;

@ShellTest(terminalWidth = 40, terminalHeight = 12)
@ContextConfiguration(classes = OrdersShellTestApplication.class)
class NarrowTerminalTest {

    @Autowired
    ShellTestClient client;

    @Test
    void rendersOrdersWithinTheConfiguredWidth() {
        var session = client.nonInterative("orders list").run();
        List<String> lines = session.screen().lines();

        assertThat(lines).isNotEmpty();
        assertThat(lines).allSatisfy(line ->
                assertThat(new AttributedString(line).columnLength())
                        .isLessThanOrEqualTo(40));
    }
}
~~~

This example illustrates setting width/height and reading the resulting screen. `OrdersShellTestApplication` is a test configuration holding the command and required dependencies. This pattern suits line-oriented output; if an application intentionally allows wide tables to overflow or scroll horizontally, assert on that contract instead of forcing every line to fit the screen width.

### Testing Multiple Dimensions

Create separate test classes or test contexts with explicit dimensions:

~~~java
@ShellTest(terminalWidth = 40, terminalHeight = 12)
@ContextConfiguration(classes = OrdersShellTestApplication.class)
class CompactTerminalTest {
    // Test wrapping, column truncation, or pagination.
}
~~~

~~~java
@ShellTest(terminalWidth = 120, terminalHeight = 40)
@ContextConfiguration(classes = OrdersShellTestApplication.class)
class WideTerminalTest {
    // Test multi-column tables and full content.
}
~~~

When tests use different terminal sizes, give each configuration a clear test context. Never mutate shared terminal sizes across tests running in parallel, as results could depend on execution order or context caching.

## 6. Testing Width and Height Separately

Width and height govern two distinct layout behaviors:

- **Width:** governs how many columns fit, wrapping points, truncation, and layout splitting.
- **Height:** governs visible row count, scroll regions, pagination, and clipped content.

Example test matrix:

| Dimensions | Scenarios to Verify |
|---|---|
| 40 × 12 | Narrow and short terminal; test wrapping, truncation, and essential info |
| 80 × 24 | Default dimensions; test standard layouts |
| 120 × 40 | Wide and tall terminal; test multi-column tables |
| 60 × 8 | Very short terminal; test pagination, scrolling, or compact notices |

You do not need to test every possible combination. Pick sizes representing your application's layout breakpoints, plus cases right below and above critical thresholds.

### What Should Width Tests Verify?

- Headers do not collide with data.
- Essential columns remain visible.
- Descriptions wrap or truncate according to rules.
- Tables stay within screen width when fit-to-screen is guaranteed.
- Critical words or identifiers are not split awkwardly when values must stay intact.

### What Should Height Tests Verify?

- Key headers or prompts remain visible.
- The last line does not overwrite a status bar.
- Long lists show pagination or scroll indicators properly.
- Clipped content remains reachable through designed navigation.
- Dialogs do not overflow the viewport without a way to dismiss them.

Do not assert that `lines().size()` equals a fixed constant when the shell renders prompts, status bars, or blank lines dynamically. Assert on meaningful regions and visible text.

## 7. Measuring Display Width Instead of String.length()

`String.length()` counts UTF-16 code units, not terminal display columns. A Vietnamese character with combining marks may span multiple code points; East Asian characters typically occupy two columns; emojis may comprise multiple code points yet render as one grapheme.

JLine provides `AttributedString.columnLength()` to compute display width in columns. Example:

~~~java
import org.jline.utils.AttributedString;

String label = "Customer Nguyễn An";
int displayColumns = new AttributedString(label).columnLength();
~~~

When testing rendered lines:

~~~java
assertThat(new AttributedString(line).columnLength())
        .isLessThanOrEqualTo(40);
~~~

This measurement is far more accurate than `line.length() <= 40` whenever output includes Vietnamese diacritics, East Asian characters, or emojis. For complex grapheme clusters, exact width still depends on terminal capabilities and JLine configuration; if your application targets specific terminals, test against both the emulator and real target terminals.

## 8. Fixing Time with Clock

Never call `LocalDateTime.now()` or `Instant.now()` directly inside testable logic when timestamps appear in output. Inject a `Clock` so tests can fix the timestamp:

~~~java
import java.time.Clock;
import java.time.Instant;
import java.time.ZoneId;

public class ReportService {

    private final Clock clock;

    public ReportService(Clock clock) {
        this.clock = clock;
    }

    public String generatedAt() {
        return Instant.now(clock).toString();
    }
}
~~~

In tests:

~~~java
Clock fixedClock = Clock.fixed(
        Instant.parse("2026-10-15T08:30:00Z"),
        ZoneId.of("UTC"));

ReportService service = new ReportService(fixedClock);

assertThat(service.generatedAt())
        .isEqualTo("2026-10-15T08:30:00Z");
~~~

If a command formats dates in the user's timezone, inject an explicitly configured `Clock` or `ZoneId`. Never rely on the default timezone of the test runner machine.

## 9. Fixing IDs, Randomness, and Data Ordering

UUIDs, random numbers, and collection iteration order can make snapshots change on every run.

### Generated IDs

Extract ID generation into a dependency:

~~~java
import java.util.UUID;
import java.util.function.Supplier;

public class ExportJobService {

    private final Supplier<UUID> idGenerator;

    public ExportJobService(Supplier<UUID> idGenerator) {
        this.idGenerator = idGenerator;
    }

    public UUID createJobId() {
        return idGenerator.get();
    }
}
~~~

In tests, supply a deterministic ID:

~~~java
UUID fixedId = UUID.fromString(
        "123e4567-e89b-12d3-a456-426614174000");

ExportJobService service = new ExportJobService(() -> fixedId);

assertThat(service.createJobId()).isEqualTo(fixedId);
~~~

You do not need to mock a complex random generator when a simple fixed supplier suffices.

### List Ordering

When output requires stable ordering, the service or renderer should sort by a deterministic key:

~~~java
List<OrderSummary> ordered = orders.stream()
        .sorted(Comparator.comparing(OrderSummary::orderNumber))
        .toList();
~~~

Never rely on `HashMap` iteration order or an unordered collection. If ordering is a business rule, test the sorting behavior explicitly. If ordering does not matter, compare as sets or sort lines before comparing rather than using a rigid raw string snapshot.

## 10. Fixing Locale, Timezone, Paths, and Environment

The following sources frequently cause output to diverge between developer laptops and CI:

| Source | How to Stabilize |
|---|---|
| Date/time | Inject `Clock` and `ZoneId` |
| Number/date formatting | Pass an explicit `Locale` to formatters |
| Temporary paths | Use `@TempDir`, replacing volatile prefixes with a placeholder when asserting |
| Environment variables | Inject configuration objects or set explicit test properties |
| Working directory | Pass directories explicitly instead of relying on the current working directory |
| Data ordering | Sort by a deterministic key or compare as unordered collections |

Formatter example:

~~~java
DateTimeFormatter formatter =
        DateTimeFormatter.ofPattern("dd/MM/uuuu", Locale.forLanguageTag("vi-VN"))
                .withZone(ZoneId.of("UTC"));
~~~

If a test cares only about report contents, replace the temporary directory path with a placeholder:

~~~java
String normalized = output
        .replace(temporaryDirectory.toString(), "<tmp>")
        .replace('\\', '/');
~~~

Only substitute paths when the file location is not what is under test. If a test verifies that the service writes to a specific directory, preserve and assert on the real path.

## 11. Waiting Conditionally for Asynchronous Output

Some shell commands emit output after starting—such as progress updates, background tasks, or status refreshes. Never assume final output is already on screen immediately after sending input.

Avoid `Thread.sleep(...)` with fixed durations. Tests run slower on CI and faster on local machines, making fixed sleeps both wasteful and unreliable.

In interactive sessions, wait until the screen displays the expected text with a bounded timeout:

~~~java
await()
        .atMost(Duration.ofSeconds(2))
        .untilAsserted(() ->
                ShellAssertions.assertThat(session.screen())
                        .containsText("Completed"));
~~~

Timeouts must be bounded so tests fail clearly if the application stops updating. Whenever possible, wait on business state or a completion signal rather than just waiting for a string to appear.

## 12. Output Snapshots: When to Use Them?

Snapshots help catch unexpected layout or content regressions, yet they turn brittle when storing raw ANSI codes, timestamps, UUIDs, and insignificant whitespace.

Before comparing snapshots:

1. Pick the right source: raw output, plain text, or visible screen lines.
2. Strip ANSI styles if the snapshot only verifies content.
3. Normalize newlines.
4. Fix clocks, IDs, locales, and data ordering.
5. Replace temporary paths with placeholders when paths are outside the contract.
6. Preserve whitespace when the snapshot verifies column alignment.
7. Update snapshots only after intentionally reviewing UI changes.

Content snapshot example:

~~~java
String actual = normalizeContentLines(rawOutput).stream()
        .collect(Collectors.joining("\n"));

assertThat(actual).isEqualTo("""
        Order 1024
        Status: OPEN
        Total: 22.50
        """.stripTrailing());
~~~

For tables or structured layouts, snapshot visible screen lines while preserving whitespace. Pair snapshots with structural assertions—such as headers, required columns, and max width—so failures explain clearly what broke.

Do not maintain separate snapshots for every terminal and OS combination. Test representative breakpoints and key behaviors, and run real-terminal smoke tests for nuances an emulator cannot capture.

## 13. Common Pitfalls

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Test fails even though output looks identical | Output contains ANSI escape sequences | Use `AttributedString.stripAnsi` for plain text assertions |
| Test fails on Windows but passes on Linux | Different line endings | Normalize `\r\n` and `\n` |
| Table is misaligned yet test still passes | Trimming all trailing whitespace | Preserve whitespace in layout tests |
| Width test passes despite overly narrow terminal | Using `String.length()` on Unicode text | Measure with `AttributedString.columnLength()` |
| Table wraps differently in tests vs runtime | Tests use default width while users resize terminals | Configure representative `terminalWidth` breakpoints |
| Last lines missing in test | Short terminal height or screen holds only visible viewport | Test pagination/scrolling and visible lines |
| Color tests depend on machine | Comparing raw ANSI bytes or palette codes | Parse styles and assert on semantic style attributes |
| Full-screen test breaks after stripping ANSI | Cursor movement sequences were stripped | Inspect `ShellScreen.lines()` after emulator processing |
| Snapshots change on every run | Timestamps, UUIDs, or random values | Inject fixed `Clock` and ID generators |
| Table rows change order | Unordered collection iteration | Sort by deterministic key or compare unordered |
| Dates differ in CI | Differing default locale or timezone | Specify `Locale` and `ZoneId` explicitly |
| Tests occasionally miss final output | Reading screen before async work finishes | Wait on a condition with timeout; avoid `Thread.sleep` |
| Snapshots embed developer machine paths | Temporary paths or working directories printed verbatim | Use `@TempDir` and controlled placeholders |

## 14. Output Normalization Checklist

- Clarify whether the test verifies content, styling, layout, or terminal interaction.
- Use `AttributedString.stripAnsi` for plain text assertions.
- Use `AttributedString.fromAnsi` when style verification is needed.
- Do not strip control sequences when testing full-screen redraws; read the emulator's visible screen.
- Normalize newlines across operating systems.
- Only trim whitespace when trailing spaces carry no layout meaning.
- Configure `terminalWidth` and `terminalHeight` explicitly in `@ShellTest`.
- Test narrow, default, and wide screens matching application breakpoints.
- Use `columnLength()` to measure Unicode display width.
- Fix time, IDs, randomness, locale, timezone, and data ordering.
- Use `@TempDir` and path placeholders only when exact paths are outside the contract.
- Wait on asynchronous output using bounded conditions.
- Keep snapshots focused on user-visible behavior.
- Run occasional manual checks on target terminals to verify colors, fonts, Unicode rendering, and key handling.

## 15. Practice Exercise

Write tests for an `orders list` command that renders an orders table:

1. Use `@ShellTest` with an 80 × 24 terminal and capture output via `ShellTestClient`.
2. Write a helper that strips ANSI using `AttributedString.stripAnsi`.
3. Normalize newlines and assert on headers, order IDs, and statuses.
4. Write a separate test preserving whitespace to verify column alignment.
5. Create a test context with width 40 and height 12; verify descriptions wrap or truncate per rules.
6. Create a test context with width 120 and height 40; verify extra columns appear when space permits.
7. Use `AttributedString.columnLength()` to test lines containing Vietnamese diacritics and emojis.
8. If the command displays timestamps, inject `Clock.fixed(...)` and confirm stable output.
9. If orders use generated IDs, inject a supplier returning a fixed UUID.
10. Sort data by order ID prior to rendering and assert on row order.
11. Add color tests: verify text independently of ANSI, then verify styling in a dedicated test.
12. If there is asynchronous progress output, wait for the completion message with a bounded timeout.
13. Run the suite on both Windows and Linux CI, normalizing only non-contract differences.

Once complete, explain why plain text tests can strip color codes while table tests must preserve whitespace and full-screen tests must inspect the screen after the terminal emulator processes control sequences.

## References

- [Spring Shell 3.3 – Testing](https://docs.spring.io/spring-shell/docs/3.3.0/docs/): test support, shell sessions, and emulated terminal configuration.
- [Spring Shell 3.3 – ShellTest API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/autoconfigure/ShellTest.html): `terminalWidth`, `terminalHeight`, and the 80 × 24 default size.
- [Spring Shell 3.3 – ShellScreen API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellScreen.html): reading visible lines via `lines()`.
- [Spring Shell 3.3 – ShellTestClient API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/test/ShellTestClient.html): running interactive/non-interactive sessions and reading the screen.
- [JLine 3 – Attributed Strings](https://jline.org/versions/3.x/docs/advanced/attributed-strings/): representing text with styles, colors, and attributes.
- [JLine – AttributedString API](https://javadoc.io/doc/org.jline/jline-terminal/latest/org/jline/utils/AttributedString.html): `fromAnsi`, `stripAnsi`, `styleAt`, and attributed text utilities.
- [JLine – AttributedCharSequence API](https://javadoc.io/doc/org.jline/jline-terminal/latest/org/jline/utils/AttributedCharSequence.html): measuring display width via `columnLength()`.
- [JUnit 5 – User Guide](https://junit.org/junit5/docs/current/user-guide/): test lifecycle, parameterized tests, and the extension model.
