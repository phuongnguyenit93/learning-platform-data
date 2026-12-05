# Flag-Style Booleans in the Old Model and Explicit Values in the 4.x Parser

Boolean options usually represent an on/off toggle such as `--dry-run`, `--verbose`, or `--include-archived`. How this option is entered varies by model and Spring Shell version. In the legacy annotation model of Spring Shell 3.1.x, `boolean` and `Boolean` types were handled specially as flags: users could simply specify the option name to enable the value. The new parser of Spring Shell 4.x supports valued option syntax; some early 4.0.x releases required passing explicit Boolean values. Therefore, writing `--dry-run=true` or `--dry-run false` is clear and safe across version upgrades.

There is a release-specific difference to note: the syntax documentation of early 4.0.x releases described options as always requiring a value, including Booleans; the current Spring Shell 4.0.4 stable documentation supports both valueless Boolean flags and explicit `true`/`false` values. Thus, when writing scripts or maintaining applications running across multiple 4.x releases, pass explicit values and verify the documentation for the exact version in use.

## 1. What Is a Boolean Option?

A Boolean option accepts one of two logical values: `true` or `false`. For example, in an inventory management application:

- `--dry-run`: simulate execution without saving changes.
- `--verbose`: display extra diagnostic information.
- `--include-archived`: include archived data as well.
- `--force`: allow performing an action that requires confirmation.

Unlike string or numeric options that normally take an accompanying value, Booleans are often designed as flags. When the user supplies the option, the command understands the feature is enabled; when omitted, the command uses the default value.

In Java, two types are commonly used:

| Type | Values | Meaning when option is omitted |
|---|---|---|
| `boolean` | Only `true` or `false` | Must have a concrete default value, usually `false` |
| `Boolean` | `true`, `false`, or `null` | Can additionally represent an unspecified state if configured with a `null` default |

Do not choose `Boolean` just because the type name sounds more like Boolean. Choose the type based on business semantics: if only on/off is needed, `boolean` suffices; if you need to distinguish "user made no selection" from "user selected false", use `Boolean` and configure an appropriate default value.

## 2. Legacy Annotation Model 3.1.x: Booleans Act as Flags

In Spring Shell 3.1.3, `boolean` or `Boolean` parameters have a default arity of 0. This lets the parser treat the presence of the option as a flag without requiring the user to enter an extra token.

Example report export command:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class ReportCommands {

    @ShellMethod(value = "Export inventory report.", key = "stock report")
    public String export(
            @ShellOption(value = "--dry-run", defaultValue = "false")
            boolean dryRun) {

        if (dryRun) {
            return "Simulated report export; no file written.";
        }

        return "Exported inventory report.";
    }
}
```

With `defaultValue = "false"`, the command can be called as follows:

```text
shell:>stock report
Exported inventory report.

shell:>stock report --dry-run
Simulated report export; no file written.

shell:>stock report --dry-run false
Exported inventory report.
```

In this model, `--dry-run` on its own is interpreted as enabling the flag. Users can also pass `true` or `false` explicitly as in the last example. When the option is omitted, the default value is used.

### 2.1. Default Values

The default value determines what the command does when the user omits the option.

```java
@ShellMethod(value = "Synchronize data.", key = "data sync")
public String sync(
        @ShellOption(value = "--verify", defaultValue = "true")
        boolean verify) {
    return verify ? "Sync with verification." : "Sync without verification.";
}
```

When `--verify` is omitted, the command receives `true`. To disable verification, the user passes `--verify false`. For an option defaulting to `false`, the presence of the flag enables it.

Choose defaults according to safe, expected operator behavior. For example, `--force` or `--delete` should usually default to `false`; the command performs the high-impact action only when the user explicitly enables it.

### 2.2. Distinguishing `boolean` and `Boolean`

The `boolean` type cannot hold `null`. The `Boolean` type can hold `null`, but it must be configured so the framework supplies `null` when the user omits the option.

```java
@ShellMethod(value = "Send notification.", key = "notification send")
public String send(
        @ShellOption(value = "--notify", defaultValue = ShellOption.NULL)
        Boolean notify) {

    if (notify == null) {
        return "Whether to send notification was not specified.";
    }
    return notify ? "Notification sending enabled." : "Notification sending disabled.";
}
```

`ShellOption.NULL` is a special constant specifying a default value of `null`; it differs from declaring no default. This is useful when business logic has three states: enabled, disabled, and undecided.

In Spring Shell 3.1.3 documentation examples, a `Boolean` without a declared default in the legacy annotation sample receives `false` when the option is omitted. Therefore, if you need a third state, declare `defaultValue = ShellOption.NULL` explicitly and verify it on your project's version.

## 3. Registering Booleans with the 3.x Programmatic Model

With `CommandRegistration`, you can declare a Boolean type and default value in the builder. When the target receives `CommandContext`, use `hasMappedOption(...)` if you need to know whether the option was actually passed by the user.

```java
CommandRegistration registration = CommandRegistration.builder()
        .command("stock report")
        .withOption()
            .longNames("dry-run")
            .type(boolean.class)
            .defaultValue("false")
            .and()
        .withTarget()
            .function(context -> {
                boolean dryRun = context.getOptionValue("dry-run");
                return dryRun
                        ? "Simulated report export."
                        : "Exported report.";
            })
            .and()
        .build();
```

When using wrapper `Boolean` without setting a default, the programmatic target can receive `null` if the option was not mapped:

```java
Boolean includeArchived = context.hasMappedOption("include-archived")
        ? context.getOptionValue("include-archived")
        : null;
```

This difference matters when migrating the same command between annotation and programmatic models. Read the data type documentation and test actual values for omitting the option, passing the flag, and passing `false`.

## 4. 4.x Parser: Passing Explicit Boolean Values

Spring Shell 4 moves to a new command and parser model. Command methods can use `@Command` and `@Option`; Boolean parameters are bound using named option syntax.

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ReportCommands {

    @Command(name = "stock report", description = "Export inventory report.")
    public String export(
            @Option(longName = "dry-run", defaultValue = "false")
            boolean dryRun) {

        return dryRun
                ? "Simulated report export; no file written."
                : "Exported inventory report.";
    }
}
```

With the 4.x parser, explicit value forms are:

```text
shell:>stock report --dry-run true
shell:>stock report --dry-run false
shell:>stock report --dry-run=true
shell:>stock report --dry-run=false
```

Both `--key value` and `--key=value` forms are supported. Use `true` or `false` case-insensitively according to the parser's Boolean rules.

### 4.1. Why Are Explicit Values Needed?

The 4.x parser analyzes options and arguments under a uniform structure: named options take values, and arguments are positional tokens. When every option has an explicit value, the parser easily separates a Boolean value from a subsequent argument.

Example:

```text
shell:>report export --include-archived false monthly
```

The parser can bind `false` to `--include-archived` and keep `monthly` as an argument. This explicit style reduces the chance that the next token is mistaken for a Boolean value.

### 4.2. Behavior Across 4.0.x Releases

Syntax documentation for early Spring Shell 4.0.x releases stated that when an option is specified, it always requires a value, even when its type is Boolean. Under that contract, `--dry-run` standing alone is missing a value; `--dry-run true` or `--dry-run=false` must be used.

Current Spring Shell 4.0.4 stable documentation describes broader behavior: `boolean` and `Boolean` can be used without a value, where `--verbose` equals `true`; explicit forms like `--verbose=false` or `--verbose false` are still supported. If the next token is not `true` or `false`, the parser preserves that token as an argument instead of consuming it as a Boolean value.

Therefore, when you need syntax that behaves consistently across 4.x releases or in long-lived scripts, prefer explicit values:

```text
--dry-run=true
--dry-run=false
```

If you want to use the concise flag form, confirm that your specific Spring Shell version supports it and document that convention clearly in command help.

## 5. Comparison Table of Invocation Forms Across Models

| Intent | Legacy annotation 3.1.x | Early 4.0.x parser | Stable 4.0.4 parser |
|---|---|---|---|
| Turn option off | Omit option when default is `false` | `--dry-run false` | Omit option or `--dry-run false` |
| Turn option on | `--dry-run` | `--dry-run true` | `--dry-run` or `--dry-run true` |
| Pass false explicitly | `--dry-run false` | `--dry-run false` | `--dry-run false` |
| `=` sign form | `--dry-run=false` may work depending on option parser | `--dry-run=false` | `--dry-run=false` |
| Short option | `-d` can act as a flag | `-d true` or `-d=false` | `-d` or `-d true` |

Examples in this table assume the option is declared as a Boolean type with default `false` where applicable. Actual syntax also depends on option names and the running version's parser.

## 6. Short Options and Flag Grouping Rules

In the legacy model, Boolean short options were frequently used as flags:

```java
@ShellMethod(key = "stock report")
public String report(
        @ShellOption(value = "-d", defaultValue = "false") boolean dryRun,
        @ShellOption(value = "-v", defaultValue = "false") boolean verbose) {
    return "dryRun=" + dryRun + ", verbose=" + verbose;
}
```

In POSIX-style parsers, some CLIs allow combining flags into `-dv`. Do not assume Spring Shell 4 supports this rule: 4.x syntax documentation explicitly states that short options cannot be grouped into strings like `-abc`.

With the 4.x parser, use explicit forms:

```text
shell:>stock report -d true -v true
shell:>stock report -d=false -v=false
```

Or use long names for readability in scripts:

```text
shell:>stock report --dry-run=true --verbose=false
```

## 7. Migrating a Command from a 3.x Flag to 4.x Syntax

Suppose an older command allowed operators to simulate importing data without saving changes.

**Legacy 3.1.x code:**

```java
@ShellComponent
public class ImportCommands {

    @ShellMethod(key = "stock import")
    public String importStock(
            @ShellOption(value = "--dry-run", defaultValue = "false")
            boolean dryRun) {
        return importService.run(dryRun);
    }
}
```

Old command:

```text
shell:>stock import --dry-run
```

**4.x annotation code:**

```java
@Component
public class ImportCommands {

    @Command(name = "stock import")
    public String importStock(
            @Option(longName = "dry-run", defaultValue = "false")
            boolean dryRun) {
        return importService.run(dryRun);
    }
}
```

Command clearly compatible with parsers requiring a value:

```text
shell:>stock import --dry-run true
```

Migration involves more than changing annotations. Review scripts, help documentation, README examples, and commands invoked from CI/CD or orchestration systems to update Boolean syntax.

## 8. Common Mistakes

| Symptom | Possible cause | Solution |
|---|---|---|
| Parser reports missing value for `--dry-run` | Project uses a 4.x parser requiring explicit Boolean values | Pass `--dry-run true` or `--dry-run=false` |
| Option is always `false` despite passing option name | Option name does not match parameter or parser does not recognize token as expected | Check `@ShellOption(value=...)`/`@Option(longName=...)` and inspect `help` |
| Cannot distinguish omitted from false | Using `boolean` primitive or default configured to `false` | Use `Boolean` and configure default `null` if business logic needs an unselected state |
| Boolean value mistakenly assigned to following argument | Syntax or token ordering causes ambiguity | Use explicit `--flag=true` or `--flag false` and place named options before/after per command contract |
| `-abc` does not work | 4.x parser does not support grouping short options | Write `-a true -b false -c true` or use long option names |
| `--flag maybe` fails to convert to Boolean | `maybe` is not `true` or `false` | Use valid values or change option type if another state is needed |
| Command works in REPL but old scripts fail after upgrade | Scripts still use 3.x flags | Update scripts and test non-interactively on the exact 4.x version |

## 9. Testing Boolean Options

For each command with a Boolean option, test the following cases:

1. Omit the option and verify the default.
2. Pass `true` explicitly.
3. Pass `false` explicitly.
4. For 3.x releases, test the valueless flag form.
5. For 4.x releases, test the exact syntax supported by your patch version's documentation.
6. Pass invalid values such as `yes`, `0`, or `maybe` and confirm a clear error message.
7. Test short options if the command provides short aliases.
8. Re-run the cases in non-interactive or script mode, not only in the REPL.

Example test table for `stock import --dry-run`:

| Input | Expected result when default is `false` |
|---|---|
| `stock import` | `dryRun=false` |
| `stock import --dry-run true` | `dryRun=true` |
| `stock import --dry-run false` | `dryRun=false` |
| `stock import --dry-run=true` | `dryRun=true` |
| `stock import --dry-run=false` | `dryRun=false` |
| `stock import --dry-run maybe` | Conversion/parse error |

For 3.1.x releases, add the `stock import --dry-run` case and verify the command receives `true`. For Spring Shell 4.0.4, the bare flag form is also supported by the documentation; for 4.0.x versions requiring a value, use the explicit forms in the table.

## 10. Boolean Option Design Principles

- Name options after clear actions or states: `--dry-run`, `--verbose`, `--include-archived`.
- Use `boolean` if only on/off is needed; use `Boolean` if you need to distinguish unspecified.
- Declare explicit defaults, especially for operations that mutate data.
- Use explicit `true`/`false` values in scripts and docs to avoid depending on how a parser interprets bare flags.
- Do not confuse Boolean options with positional arguments. Named options help both the parser and operators understand which parameter a value belongs to.
- When upgrading 3.x to 4.x, audit all external command invocations outside the application, not just Java code.

## 11. Summary

The legacy annotation model in Spring Shell 3.1.x handles `boolean` and `Boolean` as flags with default arity 0: omitting the option uses the default value, while the presence of the flag enables the option. Explicit `true` or `false` can be passed; if an unspecified state is needed, use `Boolean` and configure `ShellOption.NULL`.

The Spring Shell 4.x parser moved to explicit valued option syntax. Documentation for early 4.0.x releases required a value even for Booleans; stable 4.0.4 now supports both bare flags and explicit values. For readable scripts that remain compatible across releases, prefer `--flag=true` or `--flag false`, and verify behavior against the documentation and tests of your specific version.

## References

- [Spring Shell 3.1.3 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html) — sections 5.2 Short Format, 5.3 Arity, 5.5 Optional Value, 5.6 Default Value, and 5.9.2 Boolean.
- [Spring Shell 3.1.x ShellOption API](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/standard/ShellOption.html) — `arity`, `defaultValue`, `NULL` attributes, and option rules.
- [Spring Shell 4.0.4 Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) — `--key=value`, `--key value` syntax, and current Boolean option behavior.
- [Spring Shell 4.0.3 Option API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html) — option metadata in the new annotation model.
