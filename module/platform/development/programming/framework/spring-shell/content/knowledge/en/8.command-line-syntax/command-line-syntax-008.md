# Short-Option Grouping Limits Across Spring Shell Versions

In many command-line tools, users can write `-abc` instead of three separate short options `-a -b -c`. This syntax is commonly called short-option grouping or stacking. However, Spring Shell's parser does not preserve that rule across all versions: Spring Shell 3.x supports grouping boolean short options, whereas Spring Shell 4.x does not support grouping and requires an explicit value for every option, including boolean options.

This difference directly affects existing commands in scripts, user guides, and user typing habits. This lesson explains how the parser interprets syntax in each version branch, how to write compatible commands, and how to test when upgrading.

## 1. Distinguishing short options and short-option grouping

A short option is a single-character option name prefixed with a single hyphen, such as `-a`, `-b`, or `-v`. Long options usually have multiple characters and use two hyphens, such as `--all`, `--brief`, or `--verbose`.

The following three forms have different meanings:

| Syntax | Meaning |
| --- | --- |
| `-a -b -c` | Three separate short options |
| `-abc` | A grouped short string; interpretation depends on version and option types |
| `--all --brief --color` | Three separate long options |

Do not assume that every CLI parser supports `-abc`. This is a rule of the specific parser. Spring Shell 3.x and 4.x behave differently, so check the actual Spring Shell version your application uses.

## 2. Short-option grouping behavior in Spring Shell 3.x

Spring Shell 3.4.1 documentation describes that short options can be used in combined form. If options `a`, `b`, and `c` are all declared as boolean flags, users can write `-abc` to enable all three.

Example using the Spring Shell 3.x annotation model:

```java
@Component
public class InspectCommands {

    @Command(command = "inspect")
    public String inspect(
            @Option(shortNames = 'a') boolean all,
            @Option(shortNames = 'b') boolean brief,
            @Option(shortNames = 'c') boolean color) {

        return "all=" + all
                + ", brief=" + brief
                + ", color=" + color;
    }
}
```

With the three boolean options declared, invoking:

```text
inspect -abc
```

can use the grouped form equivalent to three short flags. The 3.x documentation also illustrates `-abc true` and `-abc false` for groups of boolean flags.

Option grouping fits short, independent, easy-to-remember boolean flags. Do not apply it mechanically to options that accept a string or number value. For example, `-o` might accept a file path; in that case, pass its value with value-taking option syntax like `-o report.csv` or `-o=report.csv` rather than grouping it with other flags.

Crucially, each short name must be declared on the command. The parser cannot infer the meaning of `a`, `b`, or `c` if the command has not registered the corresponding options.

## 3. Spring Shell 4.x does not support short-option grouping

Spring Shell 4 changes the command-line parsing rules. The 4.0.3 documentation explicitly states that short options cannot be grouped; for example, `-abc` is not supported as three flags `-a`, `-b`, `-c`.

A short option in Spring Shell 4 is a single character and can take a value in one of two forms:

```text
-k=value
-k value
```

Long options take the form:

```text
--key=value
--key value
```

Another important difference is that whenever an option appears, the parser always expects a value for that option, even when the Java type is `boolean`. Therefore, do not write `-a` as a standalone toggle flag out of habit from 3.x. Pass `true` or `false` explicitly.

Example using the Spring Shell 4.x annotation model:

```java
@Component
public class InspectCommands {

    @Command(name = "inspect")
    public String inspect(
            @Option(shortName = 'a') boolean all,
            @Option(shortName = 'b') boolean brief,
            @Option(shortName = 'c') boolean color) {

        return "all=" + all
                + ", brief=" + brief
                + ", color=" + color;
    }
}
```

Explicit invocations in 4.x:

```text
inspect -a=true -b=true -c=true
inspect -a true -b true -c true
inspect --all=true --brief=true --color=true
```

If you want to use the default value `false`, you can omit the corresponding option. When you want to turn it on or off, pass the boolean value explicitly. `-abc` is not an alternative syntax for three boolean options in the 4.x branch.

## 4. Quick comparison between the two versions

| Aspect | Spring Shell 3.x (e.g., 3.4.1) | Spring Shell 4.x (e.g., 4.0.3) |
| --- | --- | --- |
| Short name | Single character, e.g., `-a` | Single character, e.g., `-a` |
| Grouping multiple short boolean options | Yes, e.g., `-abc` | Not supported |
| Boolean option when passed | Can use grouped flag form per 3.x rules | Must always have a value `true` or `false` |
| Option taking a value | Use short or long option with value | `-k=value`, `-k value`, `--key=value`, or `--key value` |
| Portable syntax across versions | Use long options and explicit values | Use long options and explicit values |

This is a change in the Spring Shell parser, not a rule you can infer solely from the operating system name or from POSIX. When upgrading versions, read the syntax of the exact release rather than relying on the behavior of another CLI.

## 5. A boolean option is not the same as a valueless option

A common misconception is to treat every `boolean` option as a flag enabled merely by its presence. That behavior depends on the parser and how the option is declared.

In Spring Shell 3.x, the short-format documentation illustrates how boolean options can be grouped into `-abc`. This is a specific capability documented for short flags.

In Spring Shell 4.x, the parser needs to distinguish option values from positional arguments, so every passed option requires a value. For example:

```text
export --overwrite=true
export --overwrite false
export -o=true
export -o false
```

If `defaultValue = "false"` is declared, the command can receive `false` when the user omits the option. When the user passes the option, an explicit value must still be provided per 4.x parser rules.

For boolean options in 4.x, write `--overwrite=true` in scripts so the intent is unmistakable and the option value cannot be confused with the next positional argument.

## 6. Value-taking short options and long options

Not every short option is boolean. Some options accept strings, numbers, or paths. For instance, `-o` takes an output path and `-n` takes a record count.

The following forms represent a short option accepting a single value:

```text
report -o=summary.csv
report -o summary.csv
report --output=summary.csv
report --output summary.csv
```

In Spring Shell 4, the `-abc` syntax is not used to bundle three options. If you want to pass three different values, write them separately:

```text
search -a=active -b=before -c=created
```

or use more readable long options:

```text
search --status=active --sort=before --field=created
```

Do not assign confusing or duplicate short names within the same command. For commands with many parameters, long names usually help users read command history and scripts more easily.

## 7. Writing syntax compatible between 3.x and 4.x

If an application must support multiple Spring Shell versions or has scripts used across an upgrade period, pick a safe common syntax. The simplest approach is to avoid grouping short options and use long options with explicit values.

For example, instead of:

```text
inspect -abc
```

instruct users to write:

```text
inspect --all=true --brief=true --color=true
```

Or if the command uses short aliases:

```text
inspect -a=true -b=true -c=true
```

When writing documentation, prefer long option syntax because its meaning is self-describing. If a project still supports Spring Shell 3.x and wants to preserve the `-abc` grouping experience, clearly note that it applies only to 3.x and update examples when moving to 4.x.

Do not try to reuse the exact same annotation source code for both branches when API attributes have been renamed. For example, the 3.x annotation model uses `shortNames` and `command`, whereas Spring Shell 4 uses `shortName` and `name`. Cross-version compatibility should focus on the user-entered syntax; Java declarations must still follow the API of the dependency being built.

## 8. Customizing the parser in Spring Shell 4

Spring Shell 4 provides `CommandParser` to customize command-line parsing rules. If a product has custom syntax requirements, you can implement this interface and register the implementation as a bean in the application context for Spring Shell to use a custom parser.

Only customize the parser when there is a clear requirement, such as maintaining compatibility with a widely published legacy CLI syntax. A custom parser must handle consistently:

- Splitting command names and subcommands.
- Recognizing long options, short options, and their corresponding values.
- Handling booleans, positional arguments, and strings with spaces.
- Reporting errors when an option does not exist, lacks a value, or has invalid duplicates.
- Avoiding misinterpreting an option value as a positional argument.
- Keeping help, completion, and command execution aligned on the same syntax.

If you implement support for `-abc` yourself in a 4.x parser, you must determine precisely whether each character is a boolean flag. Do not treat every string starting with a single hyphen as a group of flags, because a short option might accept a value starting with a letter. Documentation and tests must clearly specify resolution rules for ambiguous cases.

## 9. Testing syntax during an upgrade

Testing the parser at the command level uncovers differences that unit tests on Java methods cannot catch. Run commands through the shell test client of the exact Spring Shell version or via the packaged JAR process when verifying final behavior.

Recommended test matrix:

| Case | Spring Shell 3.x | Spring Shell 4.x |
| --- | --- | --- |
| Three separate boolean short options | `-a -b -c` | `-a=true -b=true -c=true` |
| Three grouped boolean short options | `-abc` supported per 3.x documentation | Grouping not supported |
| Boolean option with explicit value | Verify per option declaration | `-a=true` or `--all=true` |
| Short option accepting a string | `-o report.csv` | `-o report.csv` or `-o=report.csv` |
| Long option accepting a string | `--output report.csv` | `--output=report.csv` or `--output report.csv` |
| Missing option value | Confirm appropriate binding error | Confirm parser reports missing value |
| Malformed boolean value | Confirm conversion error | Confirm conversion error |
| Positional argument next to option | Verify binding order | Verify binding order |

In existing scripts, search for invocations like `-abc`, `-xyz`, or similar short-flag strings. Classify each occurrence: boolean group, value-taking option, or syntax that is no longer valid. Then run regression tests with both valid and invalid commands to confirm error messages and exit codes.

## 10. Common errors and fixes

| Symptom | Cause | Fix |
| --- | --- | --- |
| `-abc` fails after upgrading to 4.x | Spring Shell 4 does not support short-option grouping | Split into `-a=true -b=true -c=true` |
| Boolean option reports missing value | 4.x parser requires a value for every option | Pass `true` or `false` explicitly |
| `-o=file` binds incorrectly | Declared short name or option type does not match | Check `shortName` and data type; try `-o file` |
| `-abc` is misinterpreted when `a` takes a string | Confusing flag grouping with a value-taking option | Avoid ambiguous syntax; write `-a=bc` if you actually intend option `a` to receive string `bc` |
| Documentation examples fail to compile | Using annotation properties from a different version | Check `shortNames` in 3.x vs. `shortName` in 4.x |
| Script works on an old machine but fails in CI | Machines use different Spring Shell dependency versions | Pin dependency version and test against the actual built artifact |

When troubleshooting, identify the dependency version first, then inspect the option declarations and command invocation. Do not modify the parser before confirming the exact syntax users actually need.

## 11. Comprehensive hands-on exercise

Create an `inspect` command with three boolean options `all`, `brief`, and `color`, each having short names `a`, `b`, `c` and corresponding long names.

1. In the Spring Shell 3.x branch, test `inspect -abc` and confirm all three boolean values are enabled.
2. Try `inspect -a -b -c` to observe the separated form.
3. In the Spring Shell 4.x branch, run `inspect -abc` and confirm grouped syntax is not supported.
4. Replace it with `inspect -a=true -b=true -c=true` and `inspect --all=true --brief=true --color=true`.
5. Add an `-o` / `--output` option taking a file path and test `-o=report.csv` and `--output=report.csv`.
6. Write integration tests for valid commands, grouped short options, missing boolean values, and value-taking options.
7. Update the README to explicitly document the syntax applicable to the Spring Shell version the project uses.

## 12. Completion criteria

| Competency | Criterion |
| --- | --- |
| Syntax recognition | Distinguish short options, long options, and short-option grouping |
| Spring Shell 3.x | Understand how short boolean options such as `-abc` are grouped |
| Spring Shell 4.x | Know that grouping is unsupported and options always require a value |
| Booleans | Pass `true`/`false` explicitly in 4.x |
| Value-taking options | Properly use `-k value`, `-k=value`, `--key value`, or `--key=value` |
| Compatibility | Choose clear common syntax for scripts running across multiple versions |
| Custom parser | Know when `CommandParser` is needed and which cases must be tested |
| Upgrades | Have regression tests for legacy commands using short-option grouping |

## References

- [Spring Shell 3.4.1 — Short Format](https://docs.spring.io/spring-shell/reference/options/short.html)
- [Spring Shell 4.0.3 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
