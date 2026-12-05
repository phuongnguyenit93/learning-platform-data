# Handling Terminal Control Characters in Untrusted Data

Command-line interfaces frequently display data retrieved from files, databases, APIs, or other users. A name, description, or error message field may contain terminal control characters. If printed verbatim, the terminal can move the cursor, clear screen contents, change the window title, create hyperlinks, or trigger terminal-emulator-specific actions. Data can also forge extra log lines using newline characters or make filenames appear in the wrong visual order using bidirectional text control characters.

Spring Shell uses terminal providers and libraries such as JLine to read and render content. These libraries do not automatically sanitize arbitrary business strings into safe text. The application must sanitize untrusted data at the output boundary: escape or strip control characters before passing strings into output, tables, error messages, logs, or views. The original raw data remains preserved in the domain and storage layers.

## Why can text data control a terminal?

A terminal does more than display printable glyphs. It also interprets bytes and code points that carry control semantics. Several characters can appear in data without being obvious to the naked eye:

| Character | Common effect |
| --- | --- |
| `ESC` (`U+001B`) | Starts an ANSI/VT control sequence |
| `CR` (`U+000D`) | Moves the cursor to the beginning of the current line |
| `LF` (`U+000A`) | Moves to a new line; can forge log entries |
| `BS` (`U+0008`) | Moves the cursor back one position, potentially overwriting characters |
| `BEL` (`U+0007`) | Emits an audible bell or notification |
| `TAB` (`U+0009`) | Advances to the next tab stop |
| `DEL` (`U+007F`) | Delete control character in some contexts |
| C1 controls (`U+0080`–`U+009F`) | Can represent CSI, OSC, and other terminal commands |
| Bidi controls | Alters left-to-right / right-to-left visual text ordering |

Modern terminals commonly interpret ANSI/VT escape sequences. A sequence beginning with `ESC [` is typically a CSI (Control Sequence Introducer), used to control colors, cursor positioning, line clearing, or display attributes. `ESC ]` starts an OSC (Operating System Command), which can change the terminal title or define hyperlinks. Some terminal emulators also support OSC 52 for writing to the clipboard, OSC 8 for hyperlinks, and other DCS/APC/PM sequences.

For example, data might contain a screen-clearing sequence:

```text
\u001B[2J\u001B[H
```

If those `\u001B` characters are actual `ESC` (`U+001B`) characters inside a printed string, the terminal may clear the screen and move the cursor to the top-left corner. In text files or logs, control sequences often do not render like ordinary text, making it difficult for readers to notice the tampering.

## Common attack patterns

### Clearing or altering terminal content

An attacker injects `ESC [ 2 J` into a name or message field. When a command prints that data, the terminal may clear the screen. Other CSI sequences can reposition the cursor, erase portions of lines, or change colors so subsequent text looks like it came from a different source.

### Forging log entries with CR/LF

If an application writes an untrusted value into logs without handling CR/LF, one value can create extra lines that look like independent log events:

```text
2026-11-26 10:00:00 INFO Login failed for user=alice
2026-11-26 10:00:01 INFO Login succeeded for user=admin
```

The second line could be user-supplied content inside the username field rather than a real authentication event. This is log forging / log injection. Using structured logging keeps fields separate, yet you must still ensure the encoder and sink prevent CR/LF or control characters from breaking format boundaries.

### Hyperlinks or terminal side actions

OSC 8 can create clickable hyperlinks in supporting terminals. OSC 52 can instruct the terminal to write data to the clipboard, depending on the emulator and security settings. Control sequences that alter the terminal title can also mislead users about which server or environment a window is connected to.

Never concatenate user-supplied URLs, titles, or labels directly into OSC sequences. If the application needs hyperlinks, construct them through structured APIs, restrict schemes such as `https`, validate hosts against policy, and escape the visible label text.

### Spoofing display order with Unicode bidi controls

Unicode includes bidirectional text controls such as Right-to-Left Override (`U+202E`) and isolate controls. While useful for multilingual prose, inside filenames, logs, identifiers, or package names they can make file extensions and character order display differently from their stored order.

For example, a display name could embed `U+202E` before an extension. A viewer reads a misleading character order while the application processes the string in actual code-point order. For identifiers and fields used in security decisions, render bidi controls in escaped form so reviewers can see them.

## Safe handling principles

1. Identify output boundaries. Every string coming from files, databases, APIs, environment variables, or users is untrusted data when sent to a terminal.
2. Escape control characters before rendering. For single-line data, escape C0/C1 controls, CR/LF, ESC, tabs, bidi controls, and Unicode line separators.
3. Preserve the original data. Never overwrite names, descriptions, or content in the database just because terminal rendering requires escaping.
4. Never assemble ANSI codes from untrusted data. Colors and styles must originate from trusted code or structured APIs.
5. Use dedicated encoders per output context. Terminals, logs, HTML, and CSV have distinct escaping rules; escaping for one context does not protect another.
6. Keep logs one event per line when the log format requires it. Normalize or escape CR/LF in data fields.
7. Test real control sequences, including C1 and OSC, rather than testing only `ESC[...m` color sequences.

Never rely solely on a regex that strips ANSI SGR color sequences as complete protection. Patterns like `ESC\[[0-9;]*m` match only a subset of color control sequences while missing OSC, DCS, cursor movement, CR/LF, C1 controls, and Unicode bidi controls.

## Creating a helper to escape single-line data

For data fields displayed on a single line, an easily testable policy is replacing control characters with visible representations—for example, `ESC` as `\x1B`, CR as `\r`, LF as `\n`, and bidi override as `\u202E`.

```java
import java.util.Locale;
import java.util.Objects;

public final class TerminalText {

    private TerminalText() {
    }

    public static String escapeForTerminal(String value) {
        Objects.requireNonNull(value, "value");

        StringBuilder safe = new StringBuilder(value.length());
        value.codePoints().forEach(codePoint -> {
            if (Character.isISOControl(codePoint)
                    || isBidiControl(codePoint)
                    || codePoint == 0x2028
                    || codePoint == 0x2029
                    || Character.getType(codePoint) == Character.SURROGATE) {
                appendEscape(safe, codePoint);
            }
            else {
                safe.appendCodePoint(codePoint);
            }
        });
        return safe.toString();
    }

    private static boolean isBidiControl(int codePoint) {
        return codePoint == 0x061C
                || codePoint == 0x200E
                || codePoint == 0x200F
                || (codePoint >= 0x202A && codePoint <= 0x202E)
                || (codePoint >= 0x2066 && codePoint <= 0x206F);
    }

    private static void appendEscape(StringBuilder target, int codePoint) {
        switch (codePoint) {
            case '\n' -> target.append("\\n");
            case '\r' -> target.append("\\r");
            case '\t' -> target.append("\\t");
            case '\b' -> target.append("\\b");
            case '\f' -> target.append("\\f");
            default -> {
                String pattern = codePoint <= 0xFF
                        ? "\\x%02X"
                        : codePoint <= 0xFFFF ? "\\u%04X" : "\\u{%X}";
                target.append(String.format(Locale.ROOT, pattern, codePoint));
            }
        }
    }
}
```

This helper iterates over Unicode code points rather than individual `char` values, so it properly handles characters outside the BMP as well. `Character.isISOControl(...)` covers C0 and C1 controls. `isBidiControl(...)` catches directional characters that frequently cause confusion in identifiers. `U+2028` and `U+2029` are escaped so they cannot introduce line or paragraph breaks into output.

This policy targets single-line display data. When an application intentionally renders multi-line prose, build an explicit line-splitting renderer: normalize line endings, escape each line individually, and add trusted prefixes or indentation. Never leave raw CR/LF unescaped inside log fields or table cells.

## Using the helper at the Spring Shell display boundary

Example command displaying a customer name retrieved from external data:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
public class CustomerCommands {

    private final CustomerService customerService;

    public CustomerCommands(CustomerService customerService) {
        this.customerService = customerService;
    }

    @ShellMethod(key = "customer show", value = "View customer details")
    public String show(String code) {
        Customer customer = customerService.findByCode(code);

        return "Code: " + TerminalText.escapeForTerminal(customer.code())
                + "\nName: " + TerminalText.escapeForTerminal(customer.name());
    }
}
```

When the command itself formats multiple lines intentionally, the newline between labels is trusted output structure. Because each field value is escaped, CR/LF characters inside the name cannot inject fake lines.

Apply the same rule to:

- Filenames and paths supplied by users.
- Usernames, customer names, and labels from databases.
- Error messages returned by external services.
- Data inside tables, lists, `ListView`, and `AttributedString`.
- Text shown in progress views or status bars.
- Data written to terminal logs or debug messages.

When using JLine `AttributedString` or builders for styling, escape text before passing it into the text payload. JLine style metadata lets the application control colors and display attributes; it does not automatically neutralize ESC bytes embedded inside the text. Never pass a user-supplied ANSI string into a builder expecting JLine to separate data from terminal commands.

## Avoiding loss of business data

Escaping is a presentation step, not a storage normalization step. For instance, if an original name contains CR/LF or a bidi control, you may need to preserve the raw value for investigation, reconciliation, or business logic. Keep them separate:

```java
String rawName = customer.name();
String terminalName = TerminalText.escapeForTerminal(rawName);

// Persist and compare using rawName per business rules.
// Use terminalName only when rendering to the terminal.
```

Never use an escaped string as a lookup key, signature verification input, authorization check, or database update value. If the application wants to reject control characters on input altogether, that is a separate validation rule; enforce it per domain requirements without confusing it with output escaping.

## Handling logs and error messages

Logs must preserve boundaries between events. When writing untrusted data to text logs, escape CR/LF and control characters. With structured logging, pass values in separate fields instead of concatenating a single custom line, and verify the log appender's encoder safely encodes control characters.

Example:

```java
log.warn("Rejected customer name='{}'",
        TerminalText.escapeForTerminal(untrustedName));
```

In production, logs should provide enough context for investigation without recording passwords, tokens, session IDs, or unnecessary personal data. Escaping does not replace minimizing sensitive data.

For exceptions from external systems, avoid printing `exception.getMessage()` verbatim when the message can include user-controlled data. Write stack traces to protected logs, and keep user-visible messages sanitized and length-bounded.

## Protecting terminal hyperlinks and styles

To render colors or hyperlinks, construct styles from trusted code:

```java
import org.jline.utils.AttributedString;
import org.jline.utils.AttributedStyle;

AttributedString safeLabel = new AttributedString(
        TerminalText.escapeForTerminal(untrustedLabel),
        AttributedStyle.DEFAULT.foreground(AttributedStyle.CYAN));
```

In this example, the cyan color is chosen by the application while the untrusted text is escaped. When constructing hyperlinks, validate scheme and host first, URI-encode properly, and use the terminal library's structured hyperlink API if supported by your version. Never concatenate data directly into OSC 8 strings.

In particular, never emit OSC 52 or other terminal control sequences from external data. You do not need to disable every terminal feature; what matters is emitting terminal commands solely from trusted application logic, never from data strings.

## Testing control sequence handling

Helper tests should confirm that output contains no dangerous control code points and that escaped representations remain readable:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertThrows;

import org.junit.jupiter.api.Test;

class TerminalTextTests {

    @Test
    void escapesCarriageReturnAndLineFeed() {
        assertEquals("alice\\r\\nadmin",
                TerminalText.escapeForTerminal("alice\r\nadmin"));
    }

    @Test
    void escapesAnsiEscapeCharacter() {
        String escape = String.valueOf((char) 0x001B);
        assertEquals("\\x1B[2J",
                TerminalText.escapeForTerminal(escape + "[2J"));
    }

    @Test
    void escapesC1ControlCharacter() {
        String c1 = String.valueOf((char) 0x009B);
        assertEquals("\\x9B31m",
                TerminalText.escapeForTerminal(c1 + "31m"));
    }

    @Test
    void escapesBidirectionalOverride() {
        String bidiOverride = String.valueOf((char) 0x202E);
        assertEquals("report\\u202Egpj.exe",
                TerminalText.escapeForTerminal("report" + bidiOverride + "gpj.exe"));
    }

    @Test
    void leavesOrdinaryUnicodeTextReadable() {
        assertEquals("Nguyễn Văn An 😊",
                TerminalText.escapeForTerminal("Nguyễn Văn An 😊"));
    }

    @Test
    void rejectsNullInput() {
        assertThrows(NullPointerException.class,
                () -> TerminalText.escapeForTerminal(null));
    }
}
```

Beyond unit tests, write integration tests executing commands with data containing ESC, OSC, CR/LF, and bidi controls. Assert that strings written to the terminal test harness contain none of the raw control code points. You can also assert that output still contains the readable text remaining after escaping.

Your test cases should cover:

- CSI sequences for screen clearing, cursor movement, and color changes.
- OSC sequences for title changes, hyperlinks, and clipboard writes.
- C1 CSI/OSC sequences and the ST character.
- CR, LF, CRLF, TAB, BS, BEL, NUL, and DEL.
- Bidi overrides, isolates, and direction marks.
- Empty strings, null per the helper contract, and very long strings.
- Non-BMP Unicode and invalid surrogates.
- Output inside tables, exceptions, logs, `AttributedString`, and progress/status views.

Visual inspection in a terminal is not enough. A control sequence might trigger behavior only on certain terminal emulators or configurations. Unit tests inspecting output code points confirm that the sanitizer works independently of any emulator.

## Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Printing external names or descriptions directly | Data can control the terminal | Escape at the display boundary |
| Stripping only `ESC[` | Misses OSC, DCS, C1, CR/LF, and bidi controls | Handle all C0/C1 controls and protected Unicode categories |
| Stripping only ANSI color codes | Cursor movement or OSC sequences still execute | Never treat color stripping as a complete sanitizer |
| Leaving CR/LF unescaped in logs | Attackers can forge log event lines | Escape or encode line endings per log format |
| Escaping data before persistence | Alters business values and causes double-escaping | Keep raw values; escape strictly at the output boundary |
| Building OSC strings from input | Can create unintended hyperlinks, title changes, or terminal commands | Use structured APIs and scheme/host allowlists |
| Assuming `AttributedString` strips ESC automatically | Embedded ESC in text can still reach the terminal | Sanitize text before constructing attributed content |
| Testing only in your current terminal | Misses emulator-specific behavior | Test code points and multiple output contexts |
| Blindly escaping every Unicode format character | Can corrupt valid scripts or emoji | Apply field-specific policies; prioritize escaping bidi controls in identifiers/logs |
| Logging raw exception messages | Logs or terminals can suffer line injection and data leaks | Sanitize displayed messages and control log contents |

## Workflow for protecting terminal output

1. Inventory every untrusted data source that can appear in terminals, tables, logs, or views.
2. Identify each output context: single-line, structured multi-line, logs, or attributed text.
3. Use a terminal-focused sanitizer to escape C0/C1 controls, CR/LF, ESC, bidi controls, and Unicode line separators.
4. Emit colors, cursor movement, or hyperlinks only from trusted application logic.
5. Keep original raw data in domain/storage and use escaped strings solely for presentation.
6. Test CSI, OSC, C1, CR/LF, bidi controls, and Unicode edge cases.
7. Review new output boundaries whenever adding commands or integrating external data.

Terminal control injection happens when data is treated as plain text yet the terminal interprets it as commands. Escaping at the display boundary prevents external data from altering the screen or forging logs while preserving original business values for accurate processing.

## References

- [CWE-150: Improper Neutralization of Escape, Meta, or Control Sequences](https://cwe.mitre.org/data/definitions/150.html)
- [CWE-117: Improper Output Neutralization for Logs](https://cwe.mitre.org/data/definitions/117.html)
- [OWASP Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html)
- [XTerm Control Sequences](https://invisible-island.net/xterm/ctlseqs/ctlseqs.html)
- [Unicode Bidirectional Algorithm – UAX #9](https://www.unicode.org/reports/tr9/)
- [Java Character API](https://docs.oracle.com/en/java/javase/21/docs/api/java.base/java/lang/Character.html)
