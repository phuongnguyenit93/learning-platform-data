# Declaring Short Names, Long Names, and Descriptions for Options

An easy-to-use command needs consistent option names and descriptions clear enough for users to know what each option does. In Spring Shell, an option can have a long name like `--output` and a short name like `-o`; both names can map to the same Java parameter. The command description and each option's description are used to generate help output, helping users discover the syntax right inside the shell.

This lesson focuses on declaring short names, long names, aliases, and descriptions using annotations in Spring Shell 3.x. The examples use `@Command` and `@Option`; at the end, there is a comparison with programmatic declaration and API notes for other version lines.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish between long names, short names, and aliases of an option.
- Declare `longNames`, `shortNames`, and `description` using `@Option`.
- Understand how multiple names map to a single command parameter.
- Write clear descriptions for commands and individual options to make help output understandable.
- Distinguish `description` from `label`, `required`, and `defaultValue`.
- Avoid name conflicts, hard-to-remember names, and misleading descriptions.
- Verify how option names appear in help output and behave when invoking commands.

## 1. Options with Long Names and Short Names

Options are named inputs that users pass to a command. Spring Shell 3.x supports two common name forms:

- **Long name**: starts with two hyphens, e.g., `--output`, `--format`, `--customer-id`.
- **Short name**: starts with one hyphen, usually a single character, e.g., `-o`, `-f`, `-i`.

Both names can be two ways to invoke the same option:

```text
report export --output report.csv
report export -o report.csv
```

In both lines, the user passes the same value for the `output` option. Short names allow fast typing in interactive sessions; long names make commands readable and self-documenting in scripts.

An option is not required to have both forms. You can declare only a long name if you want explicit syntax, or only a short name in special cases. For a long-lived CLI, the long name should generally be the primary name; the short name is a convenient shorthand.

## 2. Declaring with `@Option`

In the Spring Shell 3.x annotation model, `@Option` is placed on command method parameters. The two main attributes for declaring names are:

- `longNames`: a string array containing long names, excluding the `--` prefix.
- `shortNames`: a character array containing short names, excluding the `-` prefix.

Example:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    @Command(command = "report export", description = "Export report to a file")
    public String export(
            @Option(
                    longNames = "output",
                    shortNames = 'o',
                    description = "Output file path") String output) {
        return "Exported report to " + output;
    }
}
```

Here:

- `longNames = "output"` creates the long name `--output`.
- `shortNames = 'o'` creates the short name `-o`.
- `description` explains the meaning of the option in help.
- The Java parameter `output` receives the value whether the user invokes it by long name or short name.

Equivalent invocations:

```text
shell:> report export --output report.csv
Exported report to report.csv

shell:> report export -o report.csv
Exported report to report.csv
```

When declaring the annotation, only write the name part such as `output` or the character `o`. Spring Shell handles the display prefix and invocation syntax automatically. Do not write `longNames = "--output"` or `shortNames = '-'`.

## 3. An Option Can Have Multiple Names

Both `longNames` and `shortNames` are arrays. Spring Shell allows declaring multiple names for the same option; the first name is the primary name, and subsequent names are **aliases**.

Example:

```java
@Command(command = "customer find", description = "Find customer by name")
public String find(
        @Option(
                longNames = {"name", "customer-name"},
                shortNames = {'n', 'c'},
                description = "Customer name or alias") String name) {
    return "Finding customer: " + name;
}
```

The following invocations all map to the `name` parameter:

```text
customer find --name Lan
customer find --customer-name Lan
customer find -n Lan
customer find -c Lan
```

In this example, `name` is the primary long name and `customer-name` is a long alias; `n` is the primary short name and `c` is a short alias. Users can use whichever name fits their context, while the command method only needs to accept a single parameter.

Avoid creating too many aliases for an option. Every alias is a syntax that the development team has to maintain and document. Aliases are useful when maintaining compatibility with legacy scripts or when users are familiar with another term, but a large number of them makes help harder to read and increases the risk of conflicts.

## 4. Distinguishing Option Names from Java Parameter Names

Java parameter names and option names are related, but they do not have to be identical. `@Option` lets you declare CLI names independently from variable names inside the method.

```java
@Command(command = "customer find", description = "Find customer")
public String find(
        @Option(longNames = "customer-id", shortNames = 'i',
                description = "Customer identifier") Long id) {
    return "Customer ID: " + id;
}
```

The user enters `--customer-id` or `-i`, while the Java code works with the `id` variable. This separation is helpful when option names need to follow CLI conventions while variable names need to be concise or follow Java conventions.

For explicitly declared options, choose long names that reflect a meaning users understand. Avoid relying on Java parameter names as a long-term CLI contract: renaming a variable during refactoring could inadvertently change how the command is invoked if option names are inferred by the default conventions of the model in use.

## 5. Command Description and Option Description

A CLI has two levels of descriptions that should be distinguished.

**Command description** explains the overall action. In Spring Shell 3.x, it can be declared using the `description` attribute of `@Command`:

```java
@Command(
        command = "report export",
        description = "Export a report in the selected format and path")
```

**Option description** explains the meaning of a specific input value. This description is declared using the `description` attribute of `@Option`:

```java
@Option(
        longNames = "format",
        shortNames = 'f',
        description = "Report format: csv or json") String format
```

A complete command can declare both levels:

```java
@Component
public class ReportCommands {

    @Command(
            command = "report export",
            description = "Export report to a file in the selected format")
    public String export(
            @Option(
                    longNames = "format",
                    shortNames = 'f',
                    description = "Report format: csv or json") String format,
            @Option(
                    longNames = "output",
                    shortNames = 'o',
                    description = "Output file path") String output) {
        return "Exported " + format + " report to " + output;
    }
}
```

The command description answers "what does this command do?". The option description answers "which part does this value control?". Avoid repeating the same sentence in both places.

## 6. How Descriptions Appear in Help

Help is part of the CLI interface. When users view command help, they need to know the command name, its purpose, the options they can pass, and the meaning of each option.

With the declaration in the previous section, the information may be presented in an illustrative form like this:

```text
NAME
    report export - Export report to a file in the selected format

OPTIONS
    --format, -f
        Report format: csv or json

    --output, -o
        Output file path
```

This is a simplified example to illustrate the content, not a fixed verbatim copy of help output. Alignment, ordering, and labels may vary depending on the version, configuration, or the application's help renderer.

A good description should:

- Use concrete phrases such as "Output file path", "Maximum number of records", or "Report format".
- State units or valid value sets when that helps users choose correctly.
- Be concise yet sufficient to distinguish the option from other options.
- Avoid repeating the option name without explaining anything further.
- Omit details that only apply to the development environment if the command is distributed to other users.

## 7. Distinguishing `description` from `label`

`description` and `label` can both appear in help output, but they serve two different purposes.

| Attribute | Purpose | Example |
|---|---|---|
| `description` | Explains what the option is used for | `Output file path` |
| `label` | Sets a hint name for the option value in synopsis/help | `FILE` |
| `required` | Indicates whether the option is mandatory | `true` |
| `defaultValue` | Value used when the user does not pass the option, per binding rules | `report.csv` |

Example:

```java
@Option(
        longNames = "output",
        shortNames = 'o',
        description = "Output file path",
        label = "FILE",
        required = true) String output
```

In help output, `label` can make the synopsis easier to read, such as `--output FILE`. `label` does not replace `description` and does not change command behavior on its own. It is a display label for the type or content of the value.

Similarly, `required` and `defaultValue` affect input acceptance rules; they are not descriptive prose. When users inspect help, keep requirement and default information consistent with how the command actually executes.

## 8. Choosing Good Long Names

Long names are usually the most readable way to write options in scripts and documentation. Choose names based on the meaning of the data, not internal implementation details.

Some guidelines:

- Use clear descriptive words, e.g., `--output`, `--format`, `--customer-id`.
- Use kebab-case for multi-word names, consistently across the entire CLI.
- Avoid overly generic names like `--value`, `--data`, or `--type` if a more specific name can be chosen.
- Do not use the same long name for two different options in the same command.
- Keep names stable because external scripts and documentation may depend on them.

Comparison:

| Confusing name | Clearer name | Reason |
|---|---|---|
| `--p` | `--page-size` | Clearly states the controlled value |
| `--out` | `--output` | Predictable and consistent |
| `--id` | `--customer-id` | Avoids ambiguity when a command has multiple ID types |
| `--fmt` | `--format` | Clear meaning for new users |

There is no need to lengthen option names by repeating the entire command name. Choose just enough detail to avoid confusion within the scope of that command.

## 9. Choosing Good Short Names

Short names mainly serve quick operations. Because they are only a single character, they collide more easily than long names.

Example:

```text
report export -f csv -o report.csv
```

Some useful rules:

- Choose a character easy to associate with the long name, such as `-f` for `--format`, `-o` for `--output`.
- Keep the meaning of a character consistent across related commands whenever possible.
- Avoid assigning the same short name to two options in the same command.
- Only add a short name when it genuinely speeds up usage.
- Do not force a short name for every option if the intuitive letter is already taken.

Short names are normally declared as a single character, e.g., `shortNames = 'o'`. Meanwhile, long names are strings, e.g., `longNames = "output"`.

### 9.1. Short Option Combining

Spring Shell supports combining certain short options according to POSIX rules, which is especially useful for boolean flags. For example, flags `-a`, `-b`, `-c` can be combined into `-abc` when they are defined as boolean flags.

Do not assume every short option that takes a value can be safely combined. For options accepting strings or numbers, how combined tokens are parsed can differ and easily cause ambiguity. Use explicit separate syntax like `-o report.csv` and test the parser for the version you are using.

## 10. Aliases and Backward Compatibility

Aliases are useful when an option name is already used in old scripts or documentation. For example, a previous CLI version used `--out`, while the new version wants to standardize on `--output`.

You can keep both names for a transition period:

```java
@Option(
        longNames = {"output", "out"},
        shortNames = 'o',
        description = "Output file path") String output
```

Then `--output`, `--out`, and `-o` all map to the same parameter. The first name in `longNames` is the primary name, and the following names are aliases. Similarly, the first element in `shortNames` is the primary short name.

If an old alias needs to be removed:

1. Identify which aliases are currently in use.
2. Announce the new name in help and release notes.
3. Maintain the alias during a transition period if compatibility is required.
4. Remove the alias after there is an upgrade plan for scripts and users.

Never rename an option silently. CLIs are often invoked from automated scripts, so a name change can break pipelines or scheduled jobs even though the application still starts normally.

## 11. Declaring Options with `CommandRegistration`

Beyond annotations, Spring Shell 3.x allows building option metadata programmatically with `CommandRegistration`. This approach is useful when commands are generated from configuration or need dynamic registration.

```java
import org.springframework.shell.command.CommandRegistration;

CommandRegistration registration = CommandRegistration.builder()
        .command("report export")
        .description("Export report to a file")
        .withTarget()
            .function(context -> {
                String format = context.getOptionValue("format");
                String output = context.getOptionValue("output");
                return "Exported " + format + " to " + output;
            })
            .and()
        .withOption()
            .longNames("format")
            .shortNames('f')
            .description("Report format: csv or json")
            .required()
            .and()
        .withOption()
            .longNames("output", "out")
            .shortNames('o')
            .description("Output file path")
            .required()
            .and()
        .build();
```

In this declaration style, `longNames(...)`, `shortNames(...)`, and `description(...)` configure metadata for each option. Command-level `.description(...)` describes the overall operation. Rules for primary names and aliases still need to be organized consistently.

## 12. Notes on the Legacy Annotation Model

Some Spring Shell 3.x applications still use the legacy annotation model `@ShellMethod` and `@ShellOption`. In this model, option names are declared via the `value` attribute:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class LegacyReportCommands {

    @ShellMethod(key = "report-export", value = "Export report to a file")
    public String export(
            @ShellOption(value = {"--output", "-o"}) String output) {
        return "Exported report to " + output;
    }
}
```

In the legacy model, the `value` array contains the option invocation forms, including the `--` and `-` prefixes. This declaration style differs from `@Option` in the new annotation model, where `longNames` and `shortNames` take only the name without prefixes.

Do not mix imports from the two models in the same example. When a project uses `@ShellMethod`, follow the legacy annotation API documentation; when using `@Command` and `@Option`, use the exact package `org.springframework.shell.command.annotation`.

### 12.1. Attribute Differences in Spring Shell 4.x

In Spring Shell 4.x, the new `@Option` annotation uses singular attributes `longName` and `shortName` instead of the two arrays `longNames` and `shortNames` from 3.x. The annotation package also moved to `org.springframework.shell.core.command.annotation`.

Example using the 4.x API:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    @Command(name = "report export", description = "Export report to a file")
    public String export(
            @Option(
                    longName = "output",
                    shortName = 'o',
                    description = "Output file path") String output) {
        return "Exported report to " + output;
    }
}
```

This is a different API from the 3.x example above. When upgrading, update imports and attribute names according to the actual version; do not copy `longNames` or `shortNames` directly from 3.x to 4.x.

## 13. Common Mistakes

### Including prefixes in `longNames` or `shortNames`

In the new annotation model, use `longNames = "output"` and `shortNames = 'o'`. Do not include `--` or `-` in the annotation values because the framework handles prefixes.

### Using the wrong data type for short names

`shortNames` is a character array, so declare a character like `'o'`, not a string `"o"`. `longNames` is a string array.

### Two options having the same name

If two parameters on the same command register `--format`, the parser cannot unambiguously determine the target parameter. Check long names, short names, and aliases of all options on the command.

### Command description is too generic

Descriptions like "Run command" or "Process data" do not help users understand the action. State the main target and outcome, e.g., "Export revenue report to a file".

### Option description repeats the option name

A description like `--output: output` does not explain the value. Write "Output file path" or "Directory to save report".

### Using `label` instead of `description`

`label` only sets the value label in help/synopsis. It does not explain the purpose of the option. Declare both when needed.

### Changing the primary name while forgetting old aliases

Old scripts may stop working. If renaming an option, consider keeping an alias during a transition period and updating documentation.

## 14. Testing Option Names and Descriptions

Testing should verify both binding behavior and help information.

| Case | What to verify |
|---|---|
| Invoke by long name | Value is passed correctly to the parameter |
| Invoke by short name | The same parameter receives the equivalent value |
| Invoke by long alias | Alias is accepted just like the primary name |
| Invoke by short alias | Short alias is recognized properly |
| Two different options | No conflicts in names or aliases |
| View command help | Command and option descriptions are clear |
| Option with label | Label appears properly in synopsis if supported by the renderer |
| Option name changed | Existing scripts and docs are checked for compatibility |

Unit test example for the command method:

```java
@Test
void returnsOutputPath() {
    String result = commands.export("report.csv");

    assertEquals("Exported report to report.csv", result);
}
```

The test above only verifies method logic. To confirm that `--output`, `-o`, and aliases are recognized by the parser, run the command through the Spring Shell runtime or a command test class appropriate for the project's version. You should also inspect the actual help output to ensure metadata is surfaced in the interface.

## 15. Option Naming Design Checklist

- [ ] Every option has a meaningful long name if users need to call it in scripts.
- [ ] Short names are memorable and do not conflict with other options.
- [ ] `longNames` does not contain the `--` prefix.
- [ ] `shortNames` uses characters and does not contain the `-` prefix.
- [ ] Aliases are used intentionally; the first name is the primary name.
- [ ] The command description explains the overall action.
- [ ] Option descriptions explain the meaning of the value.
- [ ] `label`, `required`, and `defaultValue` are used for their intended purposes.
- [ ] Help output displays understandable content that matches actual syntax.
- [ ] Existing scripts are verified when changing option names.

## 16. Self-Check

**Question 1.** What invocation forms do `longNames = "output"` and `shortNames = 'o'` create?

**Suggested answer:** `--output` and `-o`; both map to the parameter annotated with `@Option`.

**Question 2.** If `longNames = {"output", "out"}`, which name is the primary name?

**Suggested answer:** `output` is the primary name because it is first in the array; `out` is an alias.

**Question 3.** How does `description` on `@Command` differ from `description` on `@Option`?

**Suggested answer:** The command description explains the overall action; the option description explains the meaning of a specific input value.

**Question 4.** Can `label = "FILE"` replace `description = "Output file path"`?

**Suggested answer:** No. Label is a display label for the value in help/synopsis; description explains the purpose of the option.

**Question 5.** When renaming `--out` to `--output`, why should you consider keeping the old alias?

**Suggested answer:** Existing scripts and users may depend on the old name. Keeping the alias maintains compatibility during the transition period.

## Conclusion

In Spring Shell 3.x, `@Option` lets you declare long names with `longNames`, short names with `shortNames`, and option descriptions with `description`. Multiple names can map to the same parameter; the first element in each array is the primary name, and the remaining elements are aliases. The `@Command` description explains the overall action, while the `@Option` description explains each input value.

Choose clear long names, memorable short names, limit aliases to what is necessary, and write descriptions oriented toward CLI users. Check the help output alongside real invocations to ensure the declared metadata forms a consistent command interface.

## References

- [Spring Shell 3.4 — `@Option` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Option.html)
- [Spring Shell 3.4 — Short Format](https://docs.spring.io/spring-shell/reference/3.4/options/short.html)
- [Spring Shell 3.4 — Annotation option](https://docs.spring.io/spring-shell/reference/3.4/options/basics/annotation.html)
- [Spring Shell 3.4 — Label](https://docs.spring.io/spring-shell/reference/3.4/options/label.html)
- [Spring Shell 3.4 — Command Registration](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/registration.html)
- [Spring Shell 4.x — `@Option` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
