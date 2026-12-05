# Limits on the Number of Short or Long Names by Version

Spring Shell lets an option have a long name such as `--format` and a short name such as `-f`. How many alternative names an option can accept depends on the API of the Spring Shell version in use. In the 3.x line, the `@Option` annotation supports multiple long names and multiple short names; in Spring Shell 4.x, each option can declare at most one long name and one short name in the annotation.

This lesson belongs to the **Options and Arguments** chapter of Spring Shell. It focuses on option name limits across versions, using aliases in Spring Shell 3.x, API changes in 4.x, and maintaining compatibility when upgrading applications.

After this lesson, you will be able to:

- Distinguish long names, short names, option aliases, and command aliases.
- Determine how many short names and long names an option can declare in Spring Shell 3.x and 4.x.
- Write correct annotations and programmatic registrations according to each version's API.
- Migrate multi-alias configurations from 3.x to 4.x.
- Choose a compatibility strategy when a CLI must continue accepting legacy option names.

## Long Names, Short Names, and Aliases

An option is a named input to a command. Long names usually have multiple characters and are written with the `--` prefix; short names are a single character and are written with the `-` prefix.

Example:

```text
report export --format csv
report export -f csv
```

Both invocations can pass the same `csv` value to the format option. When declaring aliases, one name is chosen as the primary name and the remaining names are alternative forms for the same option.

Distinguish between two kinds of aliases:

| Type | Example | Meaning |
| --- | --- | --- |
| Option alias | `--format`, `--output-format`, `-f` | Multiple ways to supply the same value for one option. |
| Command alias | `report export`, `export-report` | Multiple names to invoke the same command. |

Command aliases do not increase the number of long or short names an option is allowed to declare. These are two independent pieces of metadata.

## Limits in Spring Shell 3.x

In the modern annotation API of Spring Shell 3.x, `@Option` declares:

- `longNames` of type `String[]`.
- `shortNames` of type `char[]`.

Each array can contain multiple names. The first element is the primary name; subsequent elements are aliases of the same option. The API does not impose a specific numeric maximum in the declaration; the practical limit is determined by array size and CLI usability.

Example using Spring Shell 3.4.x:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(command = "report export")
    public String export(
            @Option(
                    longNames = {"format", "output-format"},
                    shortNames = {'f', 'o'},
                    description = "Export file format") String format) {
        return "Export format: " + format;
    }
}
```

With this declaration, the primary names are `--format` and `-f`. The two aliases are `--output-format` and `-o`. Users can invoke:

```text
report export --format csv
report export --output-format csv
report export -f csv
report export -o csv
```

All four invocations provide the value for the method's `format` parameter. Each short name is still a single character; `shortNames` is an array of characters, not arbitrary strings.

### Declaring Multiple Names with CommandRegistration

Spring Shell 3.x also supports multiple names in programmatic registration. The builder provides `longNames(String...)` and `shortNames(Character...)`:

```java
import org.springframework.shell.command.CommandRegistration;

CommandRegistration registration = CommandRegistration.builder()
    .command("report export")
    .withOption()
        .longNames("format", "output-format")
        .shortNames('f', 'o')
        .type(String.class)
        .required()
        .and()
    .withTarget()
        .function(ctx -> "Export format: " + ctx.getOptionValue("format"))
        .and()
    .build();
```

Here, the long names and short names still belong to a single option. Using the builder or annotations does not change the 3.x alias rules.

### Legacy Annotations in the 3.x Line

Spring Shell 3.x also includes the legacy `@ShellMethod` and `@ShellOption` annotation model. The `value` attribute of `@ShellOption` accepts an array of option names, which can include both long and short forms:

```java
@ShellMethod(key = "report export")
String export(
        @ShellOption(value = {
                "--format", "--output-format", "-f", "-o"
        }) String format) {
    return "Export format: " + format;
}
```

This is the legacy model. When writing new code in Spring Shell 3.x, prefer `@Command` and `@Option`; when maintaining older applications, clearly identify which annotation model is in use so you do not confuse `@ShellOption`'s `value` with `@Option`'s `longNames` and `shortNames`.

## Limits in Spring Shell 4.x

Spring Shell 4.x changes the structure of the `@Option` annotation. The stable 4.0.3/4.0.4 API declares:

- `longName` of type `String`.
- `shortName` of type `char`.

Therefore, an option can declare either zero or one short name; similarly, it can declare either zero or one long name. You cannot pass an array of multiple names into a single `@Option` as in 3.x.

Valid example in Spring Shell 4.x:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(name = "report export")
    public String export(
            @Option(
                    longName = "format",
                    shortName = 'f',
                    description = "Export file format") String format) {
        return "Export format: " + format;
    }
}
```

Users invoke the command with `--format csv` or `-f csv`. Declarations such as `longNames = {"format", "output-format"}` or `shortNames = {'f', 'o'}` are not part of the 4.x annotation signature and will not compile.

### Programmatic Model in 4.x

In Spring Shell 4.x, `CommandOption` is a record holding one `char shortName` and one `String longName`. Its builder likewise provides `shortName(char)` and `longName(String)`, each accepting a single value:

```java
import org.springframework.shell.core.command.CommandOption;

CommandOption option = CommandOption.with()
    .longName("format")
    .shortName('f')
    .type(String.class)
    .required(true)
    .build();
```

A `Command` can contain multiple `CommandOption` instances, so a command can still have many independent options. The limit here applies to the number of names per option, not to the total number of options on a command.

## Version Comparison Matrix

| API | Long names per option | Short names per option | Option aliases |
| --- | --- | --- | --- |
| Spring Shell 3.x `@Option` | Multiple (`String[] longNames`) | Multiple (`char[] shortNames`) | Elements after the first are aliases. |
| Spring Shell 3.x `CommandRegistration` | Multiple (`longNames(String...)`) | Multiple (`shortNames(Character...)`) | Supports multiple names on the same option. |
| Spring Shell 3.x legacy `@ShellOption` | Multiple names in `value` | Multiple names in `value` | The `value` array can hold both long and short names. |
| Spring Shell 4.x `@Option` | At most one (`String longName`) | At most one (`char shortName`) | No alias array for options. |
| Spring Shell 4.x `CommandOption` | At most one (`String longName`) | At most one (`char shortName`) | Data model stores a single pair of names. |

Note: a short name is always a single character in both version lines. Supporting multiple short names in 3.x means multiple single-character aliases, not that an alias can consist of multiple characters like `-out`.

## Multiple Options in the Same Command

The single-pair name limit in Spring Shell 4.x does not restrict how many independent options a command can accept. Each method parameter can declare its own `@Option`:

```java
@Command(name = "report export")
public String export(
        @Option(longName = "format", shortName = 'f') String format,
        @Option(longName = "output", shortName = 'o') String output,
        @Option(longName = "overwrite") boolean overwrite) {
    return "format=" + format
            + ", output=" + output
            + ", overwrite=" + overwrite;
}
```

This command has three independent options:

| Option | Long name | Short name |
| --- | --- | --- |
| Format | `--format` | `-f` |
| Output path | `--output` | `-o` |
| Overwrite | `--overwrite` | Not declared |

Each option has at most one long name and one short name, but a command can declare as many option parameters as needed by business logic and the method signature.

## Command Aliases Are Not Option Aliases

In Spring Shell 4.x, the `@Command` annotation still has an array `alias` attribute to declare multiple alternative names for the command. Example:

```java
@Command(
    name = "report export",
    alias = {"export-report", "report save"})
public String export(
        @Option(longName = "format", shortName = 'f') String format) {
    return "Export format: " + format;
}
```

Here, users can invoke the command as `report export`, `export-report`, or `report save`. Even though the command has multiple aliases, the `format` option still only has `--format` and `-f`. You cannot use `@Command(alias = ...)` to add aliases such as `--output-format` to an option.

## Migrating an Application from 3.x to 4.x

When upgrading, multi-name declarations in 3.x `@Option` must be reviewed. For example:

```java
// Spring Shell 3.x
@Option(
    longNames = {"format", "output-format"},
    shortNames = {'f', 'o'}) String format
```

This cannot be copied verbatim to the 4.x annotation. Several strategies exist depending on compatibility goals.

### Choose One Canonical Name

If old syntax does not need to be preserved, keep one long name and one short name:

```java
@Option(longName = "format", shortName = 'f') String format
```

At the same time, update scripts, documentation, examples, and usage guides to invoke `--format` or `-f`.

### Keep Old Names as Separate Options

If a transition period is needed, you can declare the old name as a separate option and merge the values inside the method. Explicitly handle the case where the user passes both:

```java
@Command(name = "report export")
public String export(
        @Option(longName = "format", shortName = 'f') String format,
        @Option(longName = "output-format") String legacyFormat) {

    if (format != null && legacyFormat != null) {
        throw new IllegalArgumentException(
            "Pass only one of --format or --output-format");
    }

    String selectedFormat = format != null ? format : legacyFormat;
    return "Export format: " + selectedFormat;
}
```

These are two independent options handled together in the method, not true aliases of a single option. Help output will show two separate options, and the application must define how to handle both appearing simultaneously.

### Normalize Legacy Names with a Custom Parser

If you want to keep multiple spellings while having only one canonical option in command metadata, you can implement a custom `CommandParser` to rewrite old names to canonical names before delegating to the default parser. For instance, normalize `--output-format` to `--format` and `-o` to `-f`.

This keeps the handler aware of only one option, but the parser must process tokens accurately without replacing text inside quoted values or normal arguments. Test cases involving spaces, `=`, quoting, and escaping thoroughly before using in production.

## Common Errors

| Symptom | Cause | Solution |
| --- | --- | --- |
| `longNames` fails to compile in 4.x | 4.x API uses `String longName`. | Pick one long name for the option. |
| `shortNames` fails to compile in 4.x | 4.x API uses `char shortName`. | Pick one short character for the option. |
| Only one of the 3.x names works after upgrading | Remaining aliases were not migrated. | Update scripts or add a separate compatibility option / normalizing parser. |
| Confusing command aliases with option aliases | The two alias kinds live on different annotations. | Use `@Command(alias = ...)` for command names; use `@Option` for option names. |
| Using a multi-character string as a short name | Short names are single characters only. | Use a long name such as `--output-format` for multi-character names. |
| User passes both canonical and compatibility names | Two separate options are both supplied. | Reject simultaneous use or define explicit precedence. |

## Checklist for Choosing Option Names

1. Identify the Spring Shell version and annotation package in use.
2. Choose one clear long name as the canonical name.
3. Choose one memorable short character if the command is frequently typed manually.
4. In Spring Shell 3.x, add aliases only when there is a clear compatibility or usability need.
5. In Spring Shell 4.x, do not pass name arrays into `@Option`; if preserving legacy syntax is required, pick a tested compatibility solution.
6. Verify command aliases independently from option names.
7. Update documentation, help text, scripts, and tests after renaming.

## Key Takeaway

Spring Shell 3.x allows an option to have multiple long names and multiple short names via `longNames` and `shortNames` arrays; the first name is the primary name, and the rest are aliases. Spring Shell 4.x uses singular `longName` and `shortName`, so each option has at most one long name and one short name. The number of independent options in a command is not restricted by this change. When upgrading, decide on canonical names and a strategy for supporting old spellings instead of copying 3.x annotations verbatim to 4.x.

## References

- [Spring Shell 3.4.3 API — `@Option`](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Option.html): array-based `longNames` and `shortNames`; first element is primary name, subsequent elements are aliases.
- [Spring Shell 3.4 — Short Format](https://docs.spring.io/spring-shell/reference/3.4/options/short.html): short names and declarations via programmatic, modern annotation, and legacy annotation models.
- [Spring Shell 3.4.3 API — CommandRegistration.OptionSpec](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.OptionSpec.html): `longNames(String...)` and `shortNames(Character...)` methods.
- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): using options and arguments in Spring Shell 4.x.
- [Spring Shell 4.0.3 API — `@Option`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html): `String longName` and `char shortName`.
- [Spring Shell 4.0.3 API — `CommandOption`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html): record storing one short name and one long name per option.
