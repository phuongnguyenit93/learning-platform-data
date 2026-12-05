# Themes, Styles, and Display Resources by Category

A terminal can display more than plain text: bold headings, colors for status, success or error symbols, checkboxes, and progress animations. If every command picks its own colors and writes its own symbols, the interface quickly becomes inconsistent; when switching terminals or needing a colorless mode, updating every single place is also difficult.

Spring Shell 3.3 provides a JLine-based theming system. A theme groups three categories of display resources:

- **Style:** text presentation such as foreground color, background color, bold, highlight, selected, or disabled states.
- **Figure:** symbols used in the interface such as tick marks, error marks, warnings, arrows, and checkboxes.
- **Spinner:** alternating character frames to represent an ongoing task.

These three categories are organized in `ThemeSettings`, bound to a name via `Theme`, and looked up using `ThemeResolver`. As a result, commands or UI components can use meaningful tag names such as title, error, or warning; the theme decides the concrete presentation.

After this lesson, you will be able to:

- Distinguish styles, figures, and spinners in Spring Shell.
- Use the default theme and the `dump` theme.
- Create custom `StyleSettings`, `FigureSettings`, and `SpinnerSettings`.
- Bundle the resource categories in `ThemeSettings` and register a `Theme` as a Spring bean.
- Select a theme using `spring.shell.theme.name`.
- Use `ThemeResolver` to look up styles, figures, and spinners.
- Apply a dedicated theme to a `TerminalUI` screen.
- Write output capable of working on terminals that do not support colors or Unicode.

> Examples use Spring Shell 3.3.x and JLine 3 APIs. Classes and packages in this lesson belong to the Spring Shell 3.x model; verify against the exact version's API when upgrading the framework.

## 1. Structure of a Theme

A theme consists of a name and a set of display settings. `ThemeSettings` groups the resource categories:

~~~mermaid
flowchart TD
    A[Theme: name and settings] --> B[ThemeSettings]
    B --> C[StyleSettings]
    B --> D[FigureSettings]
    B --> E[SpinnerSettings]
    C --> F[Style tag: title, value, error, highlight]
    D --> G[Figure tag: tick, warning, error, arrow, checkbox]
    E --> H[Spinner tag: dot, line]
    I[ThemeResolver] -->|Lookup by tag| C
    I -->|Lookup by tag| D
    I -->|Lookup by tag| E
~~~

| Category | Type | Resource Examples |
|---|---|---|
| Text styling and colors | `StyleSettings` | `title`, `value`, `highlight`, `listLevelError` |
| Symbols | `FigureSettings` | `tick`, `error`, `warning`, `checkboxOn`, `rightwardsArrow` |
| Animation | `SpinnerSettings` | `dot`, `line` |

`Theme` is the contract providing a name and `ThemeSettings`. `ThemeRegistry` stores registered themes. `ThemeResolver` looks up tags under the active theme or by a specified theme name.

Spring Shell includes a default theme named `default`. The built-in `dump` theme removes colors and avoids special figures, making it suitable for simple terminals, logs, CI, or environments needing readable plain-text output.

## 2. Style: Colors and Text Emphasis

`StyleSettings` defines meaningful styles in the UI. Instead of attaching a color directly to each line of output, the application uses semantic tags:

| Tag/Property | Purpose |
|---|---|
| `title()` | Title |
| `value()` | Displayed value |
| `listKey()` and `listValue()` | Key and value in a list |
| `listLevelInfo()` | Info-level content |
| `listLevelWarn()` | Warning content |
| `listLevelError()` | Error content |
| `highlight()` | Highlighted content |
| `itemEnabled()` / `itemDisabled()` | Selectable or disabled item state |
| `itemSelected()` / `itemUnselected()` | Selected or unselected item state |
| `itemSelector()` | Currently selected index indicator |
| `background()`, `dialogBackground()` | Content or dialog background |
| `buttonBackground()`, `menubarBackground()`, `statusbarBackground()` | Background of the corresponding UI regions |

Constants such as `StyleSettings.TAG_TITLE`, `StyleSettings.TAG_LEVEL_ERROR`, and `StyleSettings.TAG_HIGHLIGHT` represent these tags. Using constants helps avoid typos in tag names.

### JLine Style Syntax

Spring Shell uses JLine's `AttributedString` and `AttributedStyle`. A style expression can combine multiple attributes separated by commas:

| Expression | Meaning |
|---|---|
| `bold` | Bold text |
| `fg:cyan` | Cyan foreground text |
| `fg:red` | Red foreground text |
| `bold,fg:bright-white` | Bright white bold text |
| `bg:blue` | Blue background |
| `fg-rgb:#ff3333` | RGB foreground text |
| `italic,underline` | Italic and underlined |

JLine supports the basic colors `black`, `red`, `green`, `yellow`, `blue`, `magenta`, `cyan`, `white` and their corresponding short forms. The prefix `bright-` or `!` requests a bright color. For RGB colors, use `fg-rgb:#RRGGBB` or `bg-rgb:#RRGGBB`.

You can specify a fallback expression using the `spec:=fallback` syntax. For example:

~~~text
fg-rgb:#ff3333:=fg:red
~~~

If the terminal or parser cannot process RGB colors, the fallback expression uses basic red. Attributes such as `bold`, `faint`, `italic`, `underline`, `inverse`, and `crossed-out` can be combined with colors.

## 3. Figure: Symbols for Status and Navigation

`FigureSettings` manages characters or symbols that appear in the UI. Commonly used tags:

| Tag/Property | Purpose |
|---|---|
| `tick()` | Success confirmation mark |
| `info()` | Info symbol |
| `warning()` | Warning symbol |
| `error()` | Error symbol |
| `checkboxOn()` / `checkboxOff()` | Checked/unchecked checkbox |
| `leftwardsArrow()` / `righwardsArror()` | Left/right arrow |
| `upwardsArrow()` / `downwardsArror()` | Up/down arrow |
| `questionMark()` | Question mark symbol |
| `leftPointingQuotation()` / `rightPointingQuotation()` | Directional indicator or quotation mark |

Some method names in the API have specific spellings, such as `downwardsArror()` and `righwardsArror()`. When calling them directly, refer to the exact names in the 3.3 API.

Figures help users recognize status faster, but you should not rely solely on icons. For example, display `✔ Saved` or `✖ Cannot connect` so the information remains clear when the terminal does not support the character or a user cannot distinguish the shape.

## 4. Spinner: Resources for In-Progress States

`SpinnerSettings` provides spinners by tag. Spring Shell 3.3 has two built-in options:

- `SpinnerSettings.TAG_DOT`: dot-style spinner.
- `SpinnerSettings.TAG_LINE`: line/rotating spinner.

Each `Spinner` consists of an array of frames and an estimated interval between frame transitions. The `Spinner` type resides in the `org.springframework.shell.component.view.control` package and has the factory method `Spinner.of(String[] frames, int interval)`.

Example of creating a custom spinner:

~~~java
import org.springframework.shell.component.view.control.Spinner;

Spinner spinner = Spinner.of(
        new String[] {"-", "\\", "|", "/"},
        100);
~~~

In this example, the frames cycle roughly every 100 milliseconds. The actual timing depends on how frequently the terminal is redrawn; this is an estimated cadence, not a precision timer.

Spinners suit long-running operations in an interactive terminal. For non-interactive mode or output redirected to a file, prefer line-by-line messages or percentage progress to avoid generating unnecessary control characters.

## 5. Creating a Custom Theme

To create a custom theme, implement the resource categories and assemble them in a class extending `ThemeSettings`. The example below creates an `ocean` theme with cyan colors, status figures, and a dot spinner.

~~~java
import org.springframework.shell.component.view.control.Spinner;
import org.springframework.shell.style.FigureSettings;
import org.springframework.shell.style.SpinnerSettings;
import org.springframework.shell.style.StyleSettings;
import org.springframework.shell.style.ThemeSettings;

class OceanStyles extends StyleSettings {

    @Override
    public String title() {
        return "bold,fg:bright-cyan";
    }

    @Override
    public String highlight() {
        return "bold,fg:yellow";
    }

    @Override
    public String listLevelInfo() {
        return "fg:cyan";
    }

    @Override
    public String listLevelWarn() {
        return "bold,fg:yellow";
    }

    @Override
    public String listLevelError() {
        return "bold,fg:red";
    }
}

class OceanFigures extends FigureSettings {

    @Override
    public String tick() {
        return "✓";
    }

    @Override
    public String info() {
        return "ℹ";
    }

    @Override
    public String warning() {
        return "⚠";
    }

    @Override
    public String error() {
        return "✖";
    }
}

class OceanSpinners extends SpinnerSettings {

    @Override
    public Spinner dot() {
        return Spinner.of(
                new String[] {".", "o", "O", "o"},
                120);
    }
}

class OceanThemeSettings extends ThemeSettings {

    OceanThemeSettings() {
        super(
                new OceanStyles(),
                new OceanFigures(),
                new OceanSpinners());
    }
}
~~~

The classes above only override the resources they want to change. Other styles, figures, or spinners continue using the default values provided by the base classes.

### Registering a Theme as a Spring Bean

Spring Shell discovers custom themes through `Theme` beans. You can register one using `Theme.of(name, settings)`:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.style.Theme;

@Configuration
public class TerminalThemeConfiguration {

    @Bean
    Theme oceanTheme() {
        return Theme.of("ocean", new OceanThemeSettings());
    }
}
~~~

`Theme` holds two pieces of information: the theme name and `ThemeSettings`. `ThemeRegistry` stores themes by name so `ThemeResolver` can find the matching configuration.

### Selecting a Theme in application.yml

After registering the bean, select the theme with the `spring.shell.theme.name` property:

~~~yaml
spring:
  shell:
    theme:
      name: ocean
~~~

If plain-text output is needed, set:

~~~yaml
spring:
  shell:
    theme:
      name: dump
~~~

The theme is selected when the application starts. Simply changing the value in the configuration file while the application is running does not automatically update existing views; if you want to select a theme at runtime, use `ThemeResolver` or configure the theme on the corresponding `TerminalUI`.

## 6. Using ThemeResolver to Look Up Resources

`ThemeResolver` is the service for looking up styles, figures, and spinners by tag. In a Spring application, you can inject this bean:

~~~java
import org.jline.utils.AttributedStyle;
import org.springframework.stereotype.Component;
import org.springframework.shell.component.view.control.Spinner;
import org.springframework.shell.style.FigureSettings;
import org.springframework.shell.style.SpinnerSettings;
import org.springframework.shell.style.StyleSettings;
import org.springframework.shell.style.ThemeResolver;

@Component
public class TerminalThemeSupport {

    private final ThemeResolver themeResolver;

    public TerminalThemeSupport(ThemeResolver themeResolver) {
        this.themeResolver = themeResolver;
    }

    public void inspectThemeResources() {
        String titleSpec =
                themeResolver.resolveStyleTag(StyleSettings.TAG_TITLE);
        AttributedStyle titleStyle =
                themeResolver.resolveStyle(titleSpec);

        String errorFigure =
                themeResolver.resolveFigureTag(FigureSettings.TAG_ERROR);
        Spinner progressSpinner =
                themeResolver.resolveSpinnerTag(SpinnerSettings.TAG_DOT);
    }
}
~~~

`resolveStyleTag()` returns the style expression under the active theme. `resolveStyle()` converts that expression into JLine's `AttributedStyle`. `resolveFigureTag()` returns the corresponding symbol string, and `resolveSpinnerTag()` returns a `Spinner`.

If you need to look up a style for a specific theme, use the overload accepting a theme name:

~~~java
String oceanTitle = themeResolver.resolveStyleTag(
        StyleSettings.TAG_TITLE,
        "ocean");
~~~

You can use `themeResolver.themeNames()` to get the list of registered theme names. If a tag is missing from a theme, check the tag and theme registration instead of manually concatenating ANSI sequences in business code.

## 7. Selecting a Theme for an Individual TerminalUI

The application-wide theme is selected using `spring.shell.theme.name`. For applications with multiple terminal UI screens, a single view might need its own look. `TerminalUIBuilder` allows passing a `ThemeResolver` and a theme name when creating the UI:

~~~java
import org.jline.terminal.Terminal;
import org.springframework.shell.component.view.TerminalUI;
import org.springframework.shell.component.view.TerminalUIBuilder;
import org.springframework.shell.style.ThemeResolver;

public TerminalUI createAdminUi(
        Terminal terminal,
        ThemeResolver themeResolver) {

    return new TerminalUIBuilder(terminal)
            .themeResolver(themeResolver)
            .themeName("ocean")
            .build();
}
~~~

`TerminalUI` also has `setThemeName(...)` and `setThemeResolver(...)`. Controls/views that support theming can receive the same resolver and theme name. This allows one screen to choose a different theme from the shell's active theme, provided that theme is registered.

Not every regular text command automatically has its own theme. Per-view theming mainly applies to terminal UI components that use `ThemeResolver`. For regular command output, use the rendering results and style tags supported by Spring Shell.

## 8. Using Style Tags Instead of Hardcoding Colors in Business Logic

Suppose a command displays check results:

~~~text
Connection check
Database: OK
Storage: WARNING
Queue: ERROR
~~~

The business layer should determine the status `OK`, `WARNING`, `ERROR`; the presentation layer selects the corresponding style and figure. When switching themes, the same status can be represented with different colors and symbols without modifying the check logic.

Some principles:

- Use semantic tags such as `TAG_TITLE`, `TAG_LEVEL_INFO`, `TAG_LEVEL_WARN`, `TAG_LEVEL_ERROR`.
- Use distinct figures for success, warning, and error.
- Keep informational content intact when color is turned off.
- Do not embed ANSI escape codes directly into service/domain code.
- Do not use color as the sole indicator; add labels or symbols.
- Use the `dump` theme to verify output without color and Unicode.

If using StringTemplate (ST) templates, Spring Shell has `StringToStyleExpressionRenderer` to convert style expression strings into JLine formatting based on `ThemeResolver`. This allows templates to use theme-based tags/styles instead of fixed color codes.

## 9. Terminal Compatibility and Fallbacks

Not all terminals support the same feature set. Environments may limit colors, lack true color support, render Unicode characters incorrectly, or handle character widths differently.

| Capability | Risk | How to Handle |
|---|---|---|
| ANSI color | Output has escape codes when redirected or on unsupported terminals | Select the `dump` theme for colorless environments |
| RGB/true color | Terminal only supports 8 or 16 colors | Use fallback expressions to basic colors |
| Unicode figure | Font or encoding does not render the character properly | Use simple ASCII symbols or the `dump` theme |
| Spinner animation | CI/log collectors do not handle in-place line updates | Use line-by-line progress messages |
| Character width | Emoji or full-width characters misalign layout | Use fixed-width figures in tables/menus |

A good theme still conveys full meaning when colors are stripped. For example, `ERROR` should have a label or `!` mark, not rely only on red color. When output needs to be saved in logs, verify the result with `dump`.

## 10. Common Errors

| Symptom | Possible Cause | How to Fix |
|---|---|---|
| Custom theme is not selected | `Theme` bean is not registered or configured name does not match | Check component/configuration scanning and `spring.shell.theme.name` |
| Theme does not change after editing YAML | Application has not been restarted | Restart the application with the new configuration |
| Style tag returns unexpected value | Tag does not exist or another theme is active | Verify tag constants and theme name |
| Colors do not appear | Terminal does not support ANSI or `dump` theme is active | Check the terminal and selected theme |
| Broken font symbols | Terminal does not support glyph or encoding | Use ASCII figures or the `dump` theme |
| Spinner does not animate | UI is not redrawn or is running in non-interactive mode | Check view lifecycle and use line-based messages in scripts |
| Single view's theme does not change | View has not received `ThemeResolver` or `themeName` | Configure via `TerminalUIBuilder` or corresponding setters |
| Template does not apply styles | Renderer is not registered with template executor | Check `StringToStyleExpressionRenderer` configuration |
| Content distinguished only by color | User/terminal cannot perceive color | Add text labels and figures for each status |

## 11. Theme Design Checklist

- Separate styles, figures, and spinners into three clear resource groups.
- Use semantic tags instead of hardcoded colors or symbols.
- Register custom themes using `Theme` beans.
- Select the application-wide theme via `spring.shell.theme.name`.
- Use `dump` to test output without color or reliance on special symbols.
- Use `ThemeResolver` to look up tags and style expressions.
- Only assign a per-view theme when a UI truly needs a different appearance.
- Check character widths and terminal fonts.
- Do not rely solely on color to communicate status.
- Test output in interactive terminals and when redirected to files/logs.

## 12. Hands-On Exercise

Create a Spring Shell application with a `system status` command:

1. Display three statuses: `Database`, `Storage`, and `Queue`.
2. Create `OceanStyles` to define styles for title, info, warning, and error.
3. Create `OceanFigures` to define symbols for success, info, warning, and error.
4. Create `OceanSpinners` with a custom spinner using `Spinner.of(...)`.
5. Combine the three groups in `OceanThemeSettings` and register a `Theme` bean named `ocean`.
6. Select the `ocean` theme with `spring.shell.theme.name`.
7. Run the command and observe styles/figures in a terminal supporting ANSI and Unicode.
8. Switch the theme to `dump` and confirm the information remains understandable without colors and special symbols.
9. Create a separate `TerminalUI` using the `ocean` theme via `TerminalUIBuilder`.
10. Explain the difference between style tags, figure tags, and spinner tags; indicate where `ThemeResolver` is needed.

When finished, describe how to change the theme without modifying the command's business logic.

## References

- [Spring Shell 3.3 – Theming](https://spring-doc.cn/spring-shell/3.3.3/customization_styling.en.html): theme system, styles, figures, and registering custom themes.
- [Spring Shell 3.3 – Theming Internals](https://spring-doc.cn/spring-shell/3.3.3/appendices_techintro_theming.en.html): JLine style expression syntax and color parsing.
- [Spring Shell 3.3 – StyleSettings API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/style/StyleSettings.html): style tags and settings.
- [Spring Shell 3.3 – FigureSettings API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/style/FigureSettings.html): symbols and figure tags.
- [Spring Shell 3.3 – SpinnerSettings API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/style/SpinnerSettings.html): spinner tags and spinner resources.
- [Spring Shell 3.3 – ThemeSettings API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/style/ThemeSettings.html): combining style, figure, and spinner settings.
- [Spring Shell 3.3 – ThemeResolver API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/style/ThemeResolver.html): looking up styles, figures, and spinners by tag and theme name.
- [Spring Shell 3.3 – TerminalUIBuilder API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/component/view/TerminalUIBuilder.html): configuring themes for terminal UI.
- [JLine 3 – Terminal](https://jline.org/versions/3.x/docs/terminal/): the terminal foundation Spring Shell uses to render output.
