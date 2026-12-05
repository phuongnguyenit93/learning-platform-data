# Reconciling Options, Arguments, Arity, and Boolean Rules After Changing Parsers

When upgrading Spring Shell 3.x to 4.x, how command parameters are declared and how the parser classifies tokens change significantly. In the old model, `@ShellMethod` parameters were usually mapped to named options based on the parameter name; options could have multiple aliases and accept multiple tokens via `arity`. In the 4.x model, an option is a named value, an argument is a positional value, and multi-valued data is declared using `@Arguments`.

If you merely swap `@ShellOption` for `@Option` while keeping the old invocation style, scripts and users may run into errors: option aliases are no longer recognized, file lists are not bound as before, or Boolean flags change how the parser classifies subsequent tokens. Therefore, you need to reconcile annotations, command-line syntax, and binding results together.

This lesson belongs to the **Migration and Upgrades** chapter. The content focuses on option/argument migration, option and collection arity, Boolean flags, new parser syntax, and bug-fix milestones in Spring Shell 4.0.x.

After this lesson, you will be able to:

- Distinguish named options from positional arguments.
- Migrate `@ShellMethod` parameters to `@Option`, `@Argument`, or `@Arguments`.
- Reconcile 3.x `OptionArity` with how multiple arguments are accepted in 4.x.
- Recognize the alias limitations of the new `@Option`.
- Predict Boolean values when an option is omitted, passed as a flag, or given an explicit value.
- Understand how the parser decides whether a `true`/`false` token belongs to a Boolean option or an argument.
- Test critical syntax patterns before switching parsers in scripts and CI.

## Model Change: Options and Arguments Are Two Different Kinds of Data

Options are named data, typically used for configuration or control flags. Arguments are positional data, typically used for the target the command operates on, such as a file name, project ID, or user name.

| Component | Spring Shell 3.3.x, legacy annotations | Spring Shell 4.x |
| --- | --- | --- |
| Command class | `@ShellComponent` | Spring bean, typically `@Component`. |
| Command method | `@ShellMethod` | `@Command`. |
| Named parameter | `@ShellOption`; parameters often inferred as options by parameter name | `@Option`. |
| Positional argument | Legacy model lacks an explicit positional argument annotation like the new model | `@Argument(index = ...)`. |
| Remaining multiple arguments | Often used an array-typed option with arity | `@Arguments` on an array or collection. |
| Option aliases | Multiple names could be declared in the `value` array | One `shortName` and one `longName` per option. |
| Option arity | Could control how many tokens an option accepts | `@Option` no longer has an arity attribute. |

Spring Shell 4.x removed the legacy annotations `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and related annotations. The new model uses `@Command`, `@Option`, `@Argument`, and `@Arguments` in package `org.springframework.shell.core.command.annotation`.

One distinction to note: Spring Shell 3.x had `position(int)` in programmatic `CommandRegistration` to map unrecognized positional tokens onto an option. That was a positional binding rule for an option, not an `@Argument` annotation on a method parameter. In 4.x, `@Argument(index = ...)` expresses positional arguments directly and more clearly.

### Example Difference Between Named Parameters and Positional Parameters

In the 3.3.x legacy model, method parameters were commonly used as named options matching the parameter name:

```java
@ShellComponent
class GreetingCommands {

    @ShellMethod(key = "greet")
    String greet(String name) {
        return "Hello " + name;
    }
}
```

The command is invoked with the parameter name:

```text
greet --name Alice
```

In Spring Shell 4.x, explicitly declare which data is an argument and which is an option:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class GreetingCommands {

    @Command(name = "greet")
    String greet(
            @Argument(index = 0, defaultValue = "World") String name,
            @Option(shortName = 'u', longName = "uppercase") boolean uppercase) {
        String greeting = "Hello " + name;
        return uppercase ? greeting.toUpperCase() : greeting;
    }
}
```

Corresponding invocations:

```text
greet Alice
greet --uppercase Alice
greet Alice --uppercase
```

In 4.x, `@Argument(index = 0)` specifies the first positional argument; `@Option` specifies a named option. Do not convert a legacy parameter to `@Argument` just because its Java name looks like a noun. First check whether users currently pass the data as `--name value` or `command value`.

## Option and Argument Syntax in the 4.x Parser

The default Spring Shell 4.x parser supports:

| Form | Example |
| --- | --- |
| Long option with space | `--format csv` |
| Long option with equals sign | `--format=csv` |
| Short option with space | `-f csv` |
| Short option with equals sign | `-f=csv` |
| Positional argument | `report.csv` |

Options and arguments can appear in various orders. Arguments are indexed from `0` within the argument group. Example:

```text
deploy release staging --version 2.4.0 --dry-run
deploy release --dry-run staging --version=2.4.0
deploy release --version=2.4.0 staging --dry-run
```

All forms above parse into the same dataset: environment argument `staging`, option `version`, and Boolean option `dry-run`.

Rules to remember:

- A short option consists of a single character.
- Clustering multiple short options like `-abc` is not supported.
- Regular options require a value.
- Boolean options can be used as flags without a value or take an explicit `true`/`false`.
- Prefer named options when there are many arguments or subcommands to avoid ambiguity.

### Quoting and Escaping

Tokens with whitespace must be wrapped in single or double quotes:

```text
report create --name "Monthly sales report"
report create --name='Monthly sales report'
```

The parser strips the outer quotes, so the received value is `Monthly sales report`. The other quote style can be used inside a value:

```text
message send --text "I'm ready"
message send --text 'He said "Ready"'
```

If you need to include the outer quote character inside a value, escape it with a backslash. Literal backslashes inside quoted values also need escaping:

```text
message send --text "He said \"Ready\""
path show --value "C:\\work\\reports"
```

Unbalanced quotes are rejected by the parser. When upgrading, test scripts containing Windows paths, nested quotes, or content with whitespace.

## Option Arity in Spring Shell 3.3.x

Arity describes how many tokens an option consumes. In 3.3.x, `CommandRegistration` and the new annotation model supported these levels:

| `OptionArity` | Minimum tokens | Maximum tokens |
| --- | ---: | ---: |
| `ZERO` | 0 | 0 |
| `ZERO_OR_ONE` | 0 | 1 |
| `EXACTLY_ONE` | 1 | 1 |
| `ZERO_OR_MORE` | 0 | Effectively unlimited |
| `ONE_OR_MORE` | 1 | Effectively unlimited |

Example in the 3.3.x annotation model:

```java
import org.springframework.shell.command.CommandRegistration.OptionArity;
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;

@Command(command = "report export")
String export(
        @Option(arity = OptionArity.EXACTLY_ONE) String format,
        @Option(arityMin = 1, arityMax = 3) String[] columns) {
    return format + ": " + Arrays.toString(columns);
}
```

With programmatic registration, min/max could be set directly:

```java
import org.springframework.shell.command.CommandRegistration;

CommandRegistration.builder()
    .command("report export")
    .withOption()
        .longNames("columns")
        .type(String[].class)
        .arity(1, 3)
        .and()
    .build();
```

Legacy annotation `@ShellOption` only allowed setting maximum arity via `arity`; it did not support setting a separate min. The new 3.3.x annotation model has `arityMin` and `arityMax`, while the programmatic API can use `arity(min, max)` or `OptionArity`.

When arity does not match, the parser can report missing or excess values. For example, an option requiring at least one and at most two values:

```text
files --items
```

Not enough values. The following two forms are valid:

```text
files --items one
files --items one two
```

Three values exceed the limit:

```text
files --items one two three
```

## Arity After Migrating to Spring Shell 4.x

In the 4.x model, `@Option` no longer has `arity`, `arityMin`, or `arityMax` attributes. Named options are used for single values; multi-valued data should be converted to positional arguments.

Spring Shell 4.x provides two annotations:

| Annotation | Used for | Parameter type |
| --- | --- | --- |
| `@Argument(index = n)` | One argument at a fixed position | A single data type. |
| `@Arguments` | A collection of remaining arguments | Array or collection such as `List`/`Set`. |

`@Arguments` collects all remaining arguments by default. Starting in Spring Shell 4.0.2, the `arity` attribute sets the maximum number of elements collected. This attribute does not express min/max like `OptionArity`; if at least or exactly some number of elements is needed, the application must validate collection size itself.

Example:

```java
@Command(name = "files inspect")
String inspect(@Arguments(arity = 3) List<String> paths) {
    if (paths.isEmpty()) {
        throw new IllegalArgumentException("At least one path is required");
    }
    return String.join(", ", paths);
}
```

Here `arity = 3` sets a maximum limit of three arguments; it does not automatically require three elements. Minimum or exact count checks must reside in command/service validation.

## Migrating Multi-Valued Options to @Arguments

A common case is a command deleting multiple files. In 3.3.x, the file list could be declared as an option accepting multiple tokens:

```java
import java.util.Arrays;

import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
class FileCommands {

    @ShellMethod(key = "rm")
    String remove(
            @ShellOption(value = {"-f", "--force"}) boolean force,
            @ShellOption(value = "--files", arity = 2) String[] files) {
        if (files.length != 2) {
            throw new IllegalArgumentException("Exactly two files are required");
        }
        return "force=" + force + ", files=" + Arrays.toString(files);
    }
}
```

3.3.x invocation:

```text
rm --files report.csv archive.zip --force
```

In 4.x, convert the file list to positional arguments:

```java
import java.util.List;

import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class FileCommands {

    @Command(name = "rm")
    String remove(
            @Option(shortName = 'f', longName = "force") boolean force,
            @Arguments(arity = 2) List<String> files) {
        if (files.size() != 2) {
            throw new IllegalArgumentException("Exactly two files are required");
        }
        return "force=" + force + ", files=" + files;
    }
}
```

4.x invocation:

```text
rm --force report.csv archive.zip
rm report.csv archive.zip --force
```

The new command separates the two data kinds more clearly: `--force` is a control option, while the files are the operated targets and thus arguments. If you need to cap at two files, `@Arguments(arity = 2)` enforces that limit; verifying exactly two files remains the responsibility of the command or service.

If business requirements dictate that the list must stay attached to a named option for external interface compatibility, consider an alternative command design or a custom parser. Do not try to move the old option `arity` onto an attribute that no longer exists on `@Option`.

## Option Alias Changes in 4.x

In 3.3.x, an option could declare multiple names. Legacy annotation example:

```java
@ShellOption(value = {"-f", "--force", "--yes"}) boolean force
```

Or the new 3.3.x annotation model could declare multiple short/long names in their respective arrays.

In 4.x, `@Option` has only one `shortName` and one `longName`:

```java
@Option(shortName = 'f', longName = "force") boolean force
```

Thus, `-f` and `--force` still point to the same option, but a third alias such as `--yes` can no longer be declared directly in the annotation. Migration requires:

1. Selecting one short name and one long name as the canonical names.
2. Updating scripts, documentation, and automation that use the old alias.
3. If multiple aliases must remain compatible, consider providing a custom `CommandParser` to normalize old aliases to the canonical name before binding.

The option's `label` attribute has also been removed. In 3.x, label was only used in help text; when moving to 4.x, move display details into `description`.

## Boolean Rules in 3.3.x

Booleans are commonly used as flags. Spring Shell 3.3.x distinguishes primitive `boolean` from wrapper `Boolean`:

| Declaration | When option omitted and no default | When flag present | When value passed |
| --- | --- | --- | --- |
| `boolean` | `false` | `true` | Can pass `true`/`false` depending on appropriate arity config. |
| `Boolean` | `null` | `true` | `true` or `false`. |
| With `defaultValue` | Default value when absent | Depends on arity/flag configuration | Write tests to confirm the command's flag and explicit-value syntax. |

The 3.3.x Types documentation illustrates that `Boolean` without a default receives `null` when absent, `--arg4` receives `true`, and `--arg4 false` receives `false`. For primitive `boolean`, Java's default value is `false`.

In legacy `@ShellOption`, default `arity` uses a heuristic: Boolean parameters have arity `0`, while other types usually have `1`. The 3.3.x Types documentation also shows `Boolean` can accept both flag `--arg4` and explicit value `--arg4 false`. If a command relies on combining defaults, flags, and explicit values, preserve those cases in tests when upgrading; you can set `arity = 1` if you want to force the option to accept one token in legacy config.

## Boolean Rules in the 4.x Parser

In Spring Shell 4.x, options of type `boolean` or `Boolean` can be used without a value:

```text
deploy release staging --dry-run
```

`--dry-run` is interpreted as `true`. Explicit values are also supported:

```text
deploy release staging --dry-run=false
deploy release --dry-run false staging
```

In the space-separated form, the parser only consumes the next token as the Boolean value if that token is `true` or `false`, case-insensitively. If the next token is neither of those values, it remains an argument:

```text
deploy release --dry-run staging
```

Here `--dry-run` is `true`; `staging` remains the environment argument. This rule distinguishes Boolean flags from positional arguments.

Example command:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class DeploymentCommands {

@Command(name = "deploy release")
String release(
        @Argument(index = 0) String environment,
        @Option(longName = "dry-run", defaultValue = "false") boolean dryRun) {
    return "environment=" + environment + ", dryRun=" + dryRun;
}
}
```

With the declaration above:

| Command | `environment` | `dryRun` |
| --- | --- | --- |
| `deploy release staging` | `staging` | `false` |
| `deploy release staging --dry-run` | `staging` | `true` |
| `deploy release --dry-run staging` | `staging` | `true` |
| `deploy release --dry-run=false staging` | `staging` | `false` |
| `deploy release --dry-run false staging` | `staging` | `false` |

If you need a three-state value (omitted, true, false), use `Boolean` instead of the primitive and do not set a default if `null` carries business meaning. If you only need an on/off flag, primitive `boolean` with an explicit default is usually clearer.

### Patch Version Notes for 4.0.x

Boolean rules had several bugs in early 4.0.x releases:

| Version | Notes | Recommendation |
| --- | --- | --- |
| 4.0.0 | Some primitive options failed to resolve when missing an explicit value. | Do not treat early release behavior as representative of the current parser. |
| 4.0.1 | Improved parser to accept Boolean options without values; bugs remained when Booleans appeared alongside arguments or subcommands. | Thoroughly test commands combining flags and positional arguments. |
| 4.0.2 | Fixed valueless Boolean flags in subcommands and valueless Boolean options when arguments are present. | This is the milestone fixing critical Boolean parser bugs. |
| 4.0.4 | Fixed escaped quote handling in `DefaultCommandParser`. | Still test scripts with nested quotes after upgrading. |

When an application needs bare Boolean flags alongside subcommands or arguments, use a patch release containing these fixes and run tests against the exact actual dependency version. Do not conclude the parser works from a simple test without arguments.

## Parser Differences and Customizability

Spring Shell 4.x provides a new `CommandParser` API. The default parser supports the option/argument syntax described above. If a system must preserve a custom syntax or normalize old aliases, you can implement `CommandParser` and register the implementation as a bean in the application context.

Only replace the parser when there is a concrete compatibility requirement. A custom parser must consistently preserve these rules:

- Recognizing command and subcommand names.
- Distinguishing named options from positional arguments.
- Handling option value tokens, including Booleans.
- Handling quoting and escaping.
- Reporting errors for missing values, extra values, or invalid syntax.
- Not altering the semantics of published scripts without a migration plan.

If you only need to add an alias or convert a multi-valued option to arguments, consider updating commands and scripts before writing a new parser. A custom parser increases syntax testing and maintenance responsibility.

## Recommended Migration Workflow

1. **Inventory existing commands:** record command names, options, aliases, data types, defaults, and scripts in use.
2. **Classify every parameter:** mark data as a named option, a single positional argument, or an argument list.
3. **Document arity:** identify whether old options accepted 0, 1, or multiple tokens; check if min/max were used.
4. **Migrate annotations:** replace legacy annotations with `@Command`, `@Option`, `@Argument`, or `@Arguments`.
5. **Standardize aliases:** keep one short name and one long name; update extra aliases in scripts or use a custom parser if required.
6. **Handle Booleans:** decide primitive vs. wrapper, defaults, and flag/explicit-value syntax.
7. **Update scripts:** convert multi-value options to positional arguments and update invocations using old aliases.
8. **Run test matrix:** test parser, binding, Booleans, arity, quoting, and command output.
9. **Upgrade along baseline:** the migration guide recommends upgrading to the latest Spring Shell 3.4.x before moving to 4.x; Spring Shell 4.x requires Spring Framework 7 and Spring Boot 4 when using Boot.

## Post-Migration Test Matrix

At a minimum, test the following cases on the exact Spring Shell 4.x version the application will ship:

| Category | Input to test | Expected result |
| --- | --- | --- |
| Named option | `--format csv` | Option value is `csv`. |
| Equals-sign option | `--format=csv` | Same result as space-separated form. |
| Short option | `-f csv` | Binds accurately to short name. |
| Positional argument | `deploy release staging` | Argument index 0 is `staging`. |
| Option after argument | `deploy release staging --dry-run` | Both argument and Boolean are accurate. |
| Boolean bare flag | `--dry-run` | Boolean is `true`. |
| Explicit Boolean false | `--dry-run=false` | Boolean is `false`. |
| Space-separated Boolean | `--dry-run false staging` | `false` is consumed as Boolean; `staging` remains an argument. |
| Boolean followed by another token | `--dry-run staging` | `staging` is not consumed as Boolean. |
| Multiple arguments | `rm file1 file2 --force` | Collection contains two files. |
| Exceeding max arity | Pass more elements than `@Arguments(arity = n)` | Parser does not collect past the set limit; remaining tokens must be handled or rejected per command declaration. |
| Quoting | `--name "Monthly sales report"` | Value preserves spaces. |
| Escaped quote | `--message "He said \"Hi\""` | Received value contains literal quotes. |
| Old alias | Use extra alias that existed in 3.x | Updated or normalized according to compatibility policy. |

Tests should run through `ShellTestClient` or the corresponding 4.x test API to verify that the parser, command registry, and argument binding work together. Calling Java methods directly does not test how the parser tokenizes input.

## Common Errors

| Symptom | Cause | Fix |
| --- | --- | --- |
| `@ShellOption` does not compile in 4.x | Legacy annotations were removed. | Migrate to `@Option`, `@Argument`, or `@Arguments`. |
| Parameter no longer accepted via `--name value` | Parameter was converted to positional `@Argument`. | Use `@Option` to preserve named syntax; update scripts if positional is desired. |
| Old option had multiple aliases but only one works | `@Option` 4.x has only one short name and one long name. | Choose canonical names, update scripts, or use a custom parser for aliases to retain. |
| `arity` no longer exists on `@Option` | Option arity was removed in 4.x. | Convert multi-value lists to `@Arguments`. |
| `@Arguments(arity = 2)` still accepts fewer than two elements | `arity` on `@Arguments` is a maximum limit, not min/max. | Validate collection size in command validation. |
| Boolean flag fails with subcommand/argument in 4.0.0/4.0.1 | Parser bug in early 4.x releases. | Use a patch containing the fix and test on the real version. |
| Token `staging` interpreted as Boolean | Using custom syntax or parser differing from default rules. | Check Boolean tokens; only `true`/`false` should be consumed as Boolean values. |
| `--verbose` does not enable flag | Default value or parameter type is not Boolean. | Use `boolean`/`Boolean`, set clear defaults, and check annotations. |
| Cannot distinguish omitted from false | Using primitive `boolean` when a three-state value is needed. | Use `Boolean` and treat `null` as omitted. |
| `-abc` is not recognized | Parser does not support clustered short options. | Write `-a -b -c` or use long options. |
| Script with unclosed quote fails | New parser checks quotes/escapes strictly. | Fix quoting and add tests for scripts with nested quotes. |

## Pre-Release Checklist

- [ ] Classified every parameter as option, single argument, or collection argument.
- [ ] Migrated `@ShellComponent`, `@ShellMethod`, and `@ShellOption` to 4.x annotations.
- [ ] Replaced legacy name-inferred parameters with `@Option` or `@Argument` as appropriate.
- [ ] Replaced multi-value options with `@Arguments` where appropriate.
- [ ] Re-verified arity: maximum cap and minimum count.
- [ ] Checked all short/long aliases and old scripts.
- [ ] Each `@Option` has at most one short name and one long name.
- [ ] Verified primitive Boolean, wrapper, defaults, and explicit false.
- [ ] Tested Boolean flags alongside arguments and subcommands on target 4.x patch.
- [ ] Tested options with `=` and with spaces.
- [ ] Tested quoting, escaping, and tokens with spaces.
- [ ] Ran command tests through the shell parser, not just direct method calls.
- [ ] Updated help, documentation, and scripts for the new syntax.

## Key Takeaways

In Spring Shell 3.3.x, an option could have multiple aliases and arity controlling how many tokens it consumed. Legacy `@ShellOption` could only specify maximum arity; the new annotation model had min/max. In 4.x, `@Option` declares only one short name and one long name, and option arity is gone. Multi-valued data should move to `@Arguments` on an array/collection; `@Arguments.arity` since 4.0.2 is a maximum limit, so minimum or exact counts require separate validation. Use `@Argument(index = ...)` for positional data. Boolean flags can omit a value; if the next token is `true` or `false`, the parser consumes it as the value, while any other token stays an argument. Test both Boolean forms with subcommands/arguments and check the patch version since key parser fixes landed in 4.0.2.

## References

- [Spring Shell 3.3.4 — Arity](https://docs.spring.io/spring-shell/reference/3.3/options/arity.html): OptionArity, min/max, and legacy annotation limits.
- [Spring Shell 3.3.4 — Types](https://docs.spring.io/spring-shell/reference/3.3/options/types.html): primitive/wrapper Boolean, default values, and flag examples.
- [Spring Shell 3.3.0 API — `ShellOption`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/ShellOption.html): aliases, default values, and Boolean arity heuristic.
- [Spring Shell 3.3.0 API — `Option`](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/annotation/Option.html): multiple short/long aliases, arity, and min/max in the new annotation model.
- [Spring Shell 3.3.4 — Legacy Option Annotation](https://docs.spring.io/spring-shell/reference/3.3/options/basics/legacyannotation.html): legacy parameters and option names.
- [Spring Shell 3.3.4 — Legacy Command Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html): `@ShellComponent`, `@ShellMethod`, and command registration.
- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): `@Option`, `@Argument`, `@Arguments`, parsing, Booleans, quoting, and escaping.
- [Spring Shell 4.0.4 API — `Option`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html): shortName, longName, required, and defaultValue attributes.
- [Spring Shell 4.0.4 API — `Argument`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html): argument index and default value.
- [Spring Shell 4.0.4 API — `Arguments`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Arguments.html): collection argument and maximum arity limit since 4.0.2.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): removal of legacy annotations, option alias limits, and upgrade baseline.
- [Spring Shell Releases](https://github.com/spring-projects/spring-shell/releases): Boolean parser, `@Arguments.arity`, and quoting fixes in 4.0.1, 4.0.2, and 4.0.4.
- [Spring Shell Issue #1263](https://github.com/spring-projects/spring-shell/issues/1263): rationale for moving multi-valued options to arguments and adding arity to `@Arguments`.
