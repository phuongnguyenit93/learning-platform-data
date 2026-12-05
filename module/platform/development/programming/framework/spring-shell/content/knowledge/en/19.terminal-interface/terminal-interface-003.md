# ANSI Colors and Terminal Capabilities

Colors help users quickly recognize success, warning, and error states in a CLI. However, not every environment where the application runs displays colors the same way. A terminal may support 8 colors, 256 colors, or truecolor; some environments only display plain text; output redirected to a file may preserve control codes instead of rendering them.

Spring Shell 4.x uses JLine to interact with the terminal and provides a theme system to format content. To build a CLI that works well across environments, you need to understand ANSI SGR, how JLine reads terminal capabilities, how Spring Shell applies themes, the `NO_COLOR` convention, and how to fall back when colors are unavailable.

## 1. What Are ANSI Colors?

An ANSI escape sequence is a control string sent along with output to instruct the terminal to change how it displays text. For text color, applications typically use the SGR (Select Graphic Rendition) group. A general SGR sequence has the form:

```text
ESC [ param-m1 ; param-m2 ; ... m
```

`ESC` is the Escape character with code `0x1B`. In Java, it can be written as `\u001B`. For example:

```java
String red = "\u001B[31m";
String reset = "\u001B[0m";

System.out.println(red + "ERROR: Cannot connect" + reset);
```

The terminal interprets `31` as setting red foreground text and `0` as resetting display attributes to default. When the terminal supports ANSI, the text is colored. If the terminal does not understand escape sequences, users may see control characters mixed into the output.

### Common SGR Codes

| Code | Meaning |
|---|---|
| `0` | Reset all display attributes |
| `1` | Bold or high intensity |
| `2` | Faint / dim |
| `3` | Italic if supported by the terminal |
| `4` | Underline |
| `7` | Swap foreground and background colors (inverse) |
| `22` | Turn off bold/faint |
| `23` | Turn off italic |
| `24` | Turn off underline |
| `27` | Turn off inverse |
| `30`–`37` | Basic foreground colors: black to white |
| `39` | Reset foreground color to default |
| `40`–`47` | Basic background colors |
| `49` | Reset background color to default |
| `90`–`97` | Bright foreground colors |
| `100`–`107` | Bright background colors |

Example combining bold and foreground color:

```java
String style = "\u001B[1;31m";
String reset = "\u001B[0m";
System.out.println(style + "ERROR" + reset + ": Invalid input");
```

You should always reset the style after formatted text. If you forget to reset, subsequent content may continue carrying the previous color or attributes.

## 2. Color Levels: 8/16, 256, and Truecolor

Not all terminals support the same color palette. Display capabilities can be divided into common levels:

| Level | Common Representation | When Used |
|---|---|---|
| 8 colors | Foreground codes `30`–`37`, background `40`–`47` | Basic terminals, broad compatibility |
| 16 colors | Adds bright range `90`–`97`, `100`–`107` | Distinguishing basic and bright colors |
| 256 colors | `38;5;n` for text, `48;5;n` for background | Terminals with a 256-color palette |
| 24-bit Truecolor | `38;2;r;g;b`, `48;2;r;g;b` | Terminals supporting direct RGB |

Examples of extended SGR codes:

```text
ESC[38;5;208m       Orange text in 256-color palette
ESC[48;5;24m        Blue background in 256-color palette
ESC[38;2;255;80;80m RGB text (255, 80, 80)
ESC[48;2;20;40;80m  RGB background (20, 40, 80)
ESC[0m               Reset style
```

Modern terminals typically support 256 colors and many support truecolor, but you should not infer this with certainty from the terminal name alone. `COLORTERM=truecolor` or `COLORTERM=24bit` is a common environment signal; it is not absolute proof that every output path will render properly.

Theme design should use basic colors as a fallback. Only use RGB for decorative details when there is a clear reason; important states still need to be conveyed by labels such as `ERROR`, `WARN`, or `SUCCESS`.

## 3. Terminal Capabilities vs. Fixed ANSI Codes

An ANSI code describes a control sequence. A terminal capability describes whether a specific terminal supports that operation and how to generate the appropriate control sequence.

JLine provides the `Terminal` interface to access capabilities based on terminfo. Instead of assuming every terminal understands the same escape code, the application can query:

- Does the terminal support color?
- How many colors does the terminal have?
- Does the terminal have control sequences to set foreground or background colors?
- Does the terminal support cursor movement, clearing the screen, or other operations?

Some important JLine APIs:

| API | Purpose |
|---|---|
| `terminal.getType()` | Get the terminal type name, typically based on `TERM` |
| `getBooleanCapability(...)` | Check a boolean capability |
| `getNumericCapability(...)` | Read a numeric capability such as maximum number of colors |
| `getStringCapability(...)` | Get the corresponding control sequence if the capability is supported |
| `terminal.puts(...)` | Write a control sequence formatted by JLine |
| `terminal.writer()` | Write text to the terminal |
| `terminal.flush()` | Flush buffered output to the terminal |

JLine uses terminal names such as `xterm-256color`, `screen-256color`, `ansi`, `windows-vtp`, or `dumb` to look up capabilities. A `dumb` terminal has very few control features and typically does not support colors. `TERM` is the terminal type name, not a simple color on/off flag.

## 4. Checking Color Capability with JLine

Spring Shell 4 integrates JLine and registers `Terminal` in the Spring context when using the JLine shell runner. You can inject the terminal bean into a service to check capabilities. There is no need to create a second `Terminal` for the same shell session.

Example of checking color capabilities:

```java
import org.jline.terminal.Terminal;
import org.jline.utils.InfoCmp.Capability;
import org.springframework.stereotype.Component;

@Component
public class TerminalColorProbe {

    private final Terminal terminal;

    public TerminalColorProbe(Terminal terminal) {
        this.terminal = terminal;
    }

    public void printCapabilities() {
        boolean colors = terminal.getBooleanCapability(Capability.colors);
        Integer maxColors = terminal.getNumericCapability(Capability.max_colors);
        boolean foregroundSequence =
                terminal.getStringCapability(Capability.set_a_foreground) != null;

        terminal.writer().println("Terminal type: " + terminal.getType());
        terminal.writer().println("Color capability: " + colors);
        terminal.writer().println("Maximum colors: " + maxColors);
        terminal.writer().println("Foreground sequence: " + foregroundSequence);
        terminal.flush();
    }
}
```

`Capability.colors` indicates whether the terminal declares color support. `max_colors` indicates the maximum number of colors if terminfo provides a value. `set_a_foreground` is the capability for setting foreground text color. You should check both the capability and the required control sequence before rendering.

The `maxColors` value may be `null` if terminfo does not provide that information. You should not infer truecolor simply because the value is large or because the terminal name contains `256color`.

### Choosing Colors and Fallbacks Before Writing Output

Add the following methods to `TerminalColorProbe` from the previous example:

```java
public boolean supportsBasicColor() {
    return terminal.getBooleanCapability(Capability.colors)
            && terminal.getStringCapability(Capability.set_a_foreground) != null;
}

public void printStatus(boolean success, String message) {
    if (supportsBasicColor()) {
        int colorIndex = success ? 2 : 1;

        try {
            terminal.puts(Capability.set_a_foreground, colorIndex);
            terminal.writer().print(success ? "SUCCESS" : "ERROR");
        }
        finally {
            terminal.puts(Capability.exit_attribute_mode);
        }
        terminal.writer().println(": " + message);
    }
    else {
        terminal.writer().println((success ? "SUCCESS" : "ERROR") + ": " + message);
    }
    terminal.flush();
}
```

In this example, color is used to emphasize the label. The message and label still convey full meaning when the terminal has no color. In production code, extract color selection into a policy or renderer so logic is not duplicated across commands.

`Terminal` is managed by Spring according to the shell lifecycle. When injecting this bean, do not close the terminal after printing; closing the terminal belongs to the shell session manager.

## 5. Handling `NO_COLOR` and Color Toggle Options

`NO_COLOR` is a widespread convention in the CLI ecosystem. When this environment variable exists and has a non-empty value, the program should disable ANSI colors by default. The specific value does not matter; both `NO_COLOR=1` and `NO_COLOR=true` are treated as enabling the convention.

```bash
NO_COLOR=1 java -jar catalog-cli.jar
```

PowerShell:

```powershell
$env:NO_COLOR = "1"
java -jar .\catalog-cli.jar
```

An empty value does not activate the convention:

```bash
NO_COLOR= java -jar catalog-cli.jar
```

The `NO_COLOR` standard allows user configuration or specific command options to override that default. A program may provide `--color=always`, `--color=never`, or `--color=auto`.

Appropriate order of precedence:

1. Explicit color option on the current invocation (`always` or `never`).
2. Explicit application color configuration.
3. Non-empty `NO_COLOR`: disable color by default.
4. Auto mode: check terminal capabilities and output type.

Do not assume Spring Shell automatically reads `NO_COLOR` and disables all themes. If the application needs to follow this convention, apply it in the output policy or corresponding theme configuration.

`NO_COLOR` only concerns color. It does not require disabling non-color attributes such as bold, underline, or italic.

Example method to check the environment variable according to the convention:

```java
private boolean noColorRequested() {
    String value = System.getenv("NO_COLOR");
    return value != null && !value.isEmpty();
}
```

If a command has `--color=always|never|auto`, handle the explicit value before checking `NO_COLOR`:

```java
public enum ColorMode {
    AUTO, ALWAYS, NEVER
}
```

In the policy class, add the method:

```java
public boolean shouldUseColor(ColorMode mode) {
    return switch (mode) {
        case ALWAYS -> true;
        case NEVER -> false;
        case AUTO -> !noColorRequested() && supportsBasicColor();
    };
}
```

`ColorMode` is an enum defined by the application. For `AUTO` mode, `supportsBasicColor()` checks the capabilities detected by JLine. If the application writes output through a separate stream instead of the terminal writer, determine whether that stream is attached to a TTY before enabling colors.

## 6. Using the `dump` Theme for Colorless Output

Spring Shell 4 has a theming system consisting of two parts:

- **Style:** text formatting such as foreground color, background color, bold, italic, or underline.
- **Figure:** symbolic characters such as checkmarks, error marks, arrows, or checkboxes.

Both parts combine into a `Theme`. The default theme is named `default`. Spring Shell also provides the `dump` theme, which uses no color styling and avoids special figures.

You can select the `dump` theme via configuration:

```yaml
spring:
  shell:
    theme:
      name: dump
```

Or use an environment variable following Spring Boot relaxed binding:

```bash
SPRING_SHELL_THEME_NAME=dump java -jar catalog-cli.jar
```

The `dump` theme is useful when output is written to a file, used in CI, or needs readable text on feature-limited terminals. It is also a good fallback when users want colorless output.

## 7. Customizing a Spring Shell Theme

If you want to keep the default theme but change accent colors, you can extend `StyleSettings`. The example below changes the style of highlighted content:

```java
import org.springframework.shell.jline.tui.style.StyleSettings;

public class BrandStyleSettings extends StyleSettings {

    @Override
    public String highlight() {
        return "bold,fg:bright-cyan";
    }
}
```

JLine style expressions support basic color names such as `red`, `green`, `yellow`, `blue`, `magenta`, `cyan`, `white`, and `black`; you can use `bright-` or `!` for bright colors. For RGB, use `fg-rgb:#ff3333` or `bg-rgb:#203040`.

You can combine styles and figures into a custom theme:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.jline.tui.style.FigureSettings;
import org.springframework.shell.jline.tui.style.Theme;
import org.springframework.shell.jline.tui.style.ThemeSettings;

@Configuration
public class TerminalThemeConfiguration {

    @Bean
    Theme brandTheme() {
        return new Theme() {
            @Override
            public String getName() {
                return "brand";
            }

            @Override
            public ThemeSettings getSettings() {
                return new ThemeSettings(
                        new BrandStyleSettings(),
                        FigureSettings.defaults());
            }
        };
    }
}
```

Select the new theme:

```yaml
spring:
  shell:
    theme:
      name: brand
```

The package name of the theming API in Spring Shell 4 is `org.springframework.shell.jline.tui.style`. Use the API matching the Spring Shell version in your project if upgrading from an older generation.

## 8. Distinguishing Terminal Capabilities from Theme Selection

A theme describes how the application wants to present content. Capabilities describe whether the terminal can perform those display operations. These two layers complement each other.

For example, a theme might request `bold,fg:bright-cyan`, while the terminal only supports 8 colors or lacks color control sequences. JLine is responsible for translating attributed styles into output appropriate for the terminal. If writing ANSI sequences directly, the application must manage fallbacks and style resets itself.

| Situation | Theme | Capability | Recommended Behavior |
|---|---|---|---|
| 256-color terminal | `default` or brand theme | Has color, many colors | Render colors according to capabilities |
| 8-color terminal | Theme with basic colors | Has color, small palette | Use basic colors and bold |
| `dumb` terminal | `dump` | No color | Print only text and ASCII symbols |
| Redirected output | `dump` or plain renderer | No suitable interactive terminal | Do not add escape sequences into the file |
| User sets `NO_COLOR` | `dump` or no-color policy | May still support color | Respect the request to disable default colors |
| Theme uses RGB but terminal lacks support | Fallback theme/style | Insufficient capability | Choose basic colors or omit colors |

Do not assume a terminal supports truecolor just because it supports ANSI. Each color level needs to be checked and have its own fallback if the application generates sequences directly.

## 9. Why Does Redirected Output Need Special Handling?

When running:

```bash
java -jar catalog-cli.jar report-list > report.txt
```

output is written to a file. Plain text files do not interpret ANSI sequences like a terminal does. If the application writes `ESC[31m` to a file, readers may see control characters or downstream file-processing tools may break.

Similarly, when running through a pipe:

```bash
java -jar catalog-cli.jar report-list | grep FAILED
```

escape sequences can prevent content from matching what `grep` or a parser expects. In automation mode, prefer plain output or structured formats like CSV/JSON.

JLine can detect some non-TTY cases and fall back to a `dumb` terminal. However, the application still needs to test its actual output paths, especially when stdout and stderr are redirected separately or commands run inside an IDE.

## 10. Color Must Not Be the Only Way to Convey Status

Not every user can distinguish all colors. Terminals may use custom palettes, light backgrounds, or dark backgrounds; red text can be hard to read on some themes.

Combine color with text and structure:

```text
[SUCCESS] Import completed: 120 records
[WARNING] 3 records were skipped
[ERROR] Database connection failed
```

When the terminal supports color, you can color `SUCCESS` green, `WARNING` yellow, and `ERROR` red. When unsupported, the labels still express the status.

Some design principles:

- Use color purposefully: status, severity, or points needing attention.
- Maintain sufficient contrast on both light and dark backgrounds.
- Do not color an entire long output when only a label needs emphasis.
- Do not rely solely on red/green to indicate failure/success.
- Do not rely on emoji or complex Unicode characters when terminals may lack fonts.
- Always provide a plain text option.

## 11. Testing Colors and Fallbacks

Testing on a single terminal is not enough. Test across multiple terminal types and execution methods.

| Environment | What to Check |
|---|---|
| Linux terminal with `xterm-256color` | Basic colors, palette, and reset sequences |
| macOS Terminal/iTerm2 | Colors, truecolor, and Unicode |
| Windows Terminal | ANSI/VT, palette, and light/dark background themes |
| Legacy Windows console | VT support and fallback |
| IDE terminal | Colors, special characters, prompt, and output redirection |
| SSH/tmux/screen | Capabilities by terminal type and intermediate session |
| Non-TTY CI or container | Do not emit ANSI into logs unless requested |
| `NO_COLOR=1` | Default output contains no color codes |
| `TERM=dumb` | Do not use unsupported control operations or colors |
| `> output.txt` or pipe | Plain content easy to read and process |

### Quick Check in the Terminal

Linux/macOS:

```bash
printf '\033[31mRED\033[0m plain text\n'
printf 'TERM=%s\n' "$TERM"
printf 'COLORTERM=%s\n' "$COLORTERM"
printf 'NO_COLOR=%s\n' "$NO_COLOR"
```

PowerShell:

```powershell
Write-Host "RED" -ForegroundColor Red
$env:TERM
$env:COLORTERM
$env:NO_COLOR
```

These commands check whether the current terminal renders colors and show environment information. They do not replace checking capabilities from JLine inside the application.

### Automated Testing

You should have tests for at least the following cases:

1. Color-capable terminal: the renderer can generate appropriate color styles.
2. Colorless terminal: content still has status labels and no escape sequences.
3. Non-empty `NO_COLOR`: colors are disabled under the default policy.
4. Empty `NO_COLOR`: does not trigger the no-color convention.
5. `--color=never`: always produces plain output.
6. `--color=always`: respects the explicit choice if the application allows it.
7. Output redirection: files contain no unintended escape sequences.

When testing output, you can check for Escape characters or `\u001B[` strings to detect ANSI sequences. For theme tests, check both the displayed content and the assigned styles; do not only compare rendered strings.

## 12. Common Errors

| Symptom | Cause | How to Fix |
|---|---|---|
| Terminal displays `^[` or `[31m` | Terminal does not process ANSI sequences | Check capabilities and use plain fallback |
| Text color bleeds into subsequent lines | Style was not reset | Use `ESC[0m` or reset capability in `finally` |
| RGB color shifts to an approximate color | Terminal only supports a smaller palette | Use basic colors or read max colors from terminfo |
| CI logs contain escape codes | Output is not attached to a TTY or lacks a no-color policy | Use the `dump` theme or disable colors when redirected |
| Incorrect `TERM` | Environment variable declares the wrong terminal type | Set `TERM` matching the actual terminal emulator |
| `TERM=dumb` yet application still prints colors manually | Code ignores capabilities | Check JLine capabilities before writing ANSI |
| `NO_COLOR` set yet Spring Shell still outputs colors | Theme does not automatically map this variable in the app | Choose `spring.shell.theme.name=dump` or implement a NO_COLOR policy |
| Red text hard to read on dark background | Terminal palette and theme are incompatible | Use bright colors, check contrast, and add text labels |
| Broken emoji or symbols | Font/terminal does not support the glyph | Choose ASCII figures or the `dump` theme |

## 13. Checklist for Designing Colored Output

- [ ] Distinguished ANSI SGR, terminal type, and terminfo capabilities.
- [ ] Used Spring Shell's theme system for standard output formatting.
- [ ] Checked `colors`, `max_colors`, and foreground capability when writing color via JLine.
- [ ] Avoided assuming every terminal supports 256 colors or truecolor.
- [ ] Provided a plain text fallback for `dumb` terminals, redirected output, and CI.
- [ ] Respected `NO_COLOR` when the variable has a non-empty value.
- [ ] Provided explicit options like `--color=auto|always|never` if the product needs color control.
- [ ] Allowed selecting the `dump` theme via `spring.shell.theme.name=dump`.
- [ ] Ensured every direct ANSI segment has a style reset.
- [ ] Avoided using color as the sole indicator of status.
- [ ] Tested on light backgrounds, dark backgrounds, Windows, IDEs, SSH, and CI.
- [ ] Verified redirected output files contain no unexpected escape sequences.

## References

1. [Spring Shell 4 – Theming](https://docs.spring.io/spring-shell/reference/customization/styling.html) – default theme, `dump` theme, `StyleSettings`, `FigureSettings`, `ThemeSettings`, and `ThemeResolver`.
2. [Spring Shell 4 – Theming Technical Introduction](https://docs.spring.io/spring-shell/reference/appendices/techintro/theming.html) – JLine style expressions, basic colors, RGB colors, and text attributes.
3. [Spring Shell 4 – `TerminalCustomizer` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/TerminalCustomizer.html) – customizing `TerminalBuilder` when terminal configuration is needed.
4. [JLine 3 – Terminal](https://jline.org/versions/3.x/docs/terminal/) – `Terminal`, `TerminalBuilder`, terminfo capabilities, and terminal colors.
5. [JLine 3 – Troubleshooting](https://jline.org/versions/3.x/docs/troubleshooting/) – non-ANSI terminals, Windows, and output redirection.
6. [NO_COLOR](https://no-color.org/) – convention for disabling ANSI colors via an environment variable.

ANSI color is a capability of the output channel, not a property always present in every terminal. Use Spring Shell's themes for consistent formatting, check capabilities with JLine when direct control is needed, and always keep content understandable when colors are turned off or the terminal only supports plain text.
