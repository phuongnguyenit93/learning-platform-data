# `@Argument` with Positional Index in Spring Shell 4.x

In Spring Shell 4.x, `@Argument` marks a command parameter as a **positional argument**. Users pass values in order instead of attaching names like `--source` or `--destination`. The `index` attribute determines the argument's position in the positional arguments list, starting from `0`.

For example, a file copy command can accept the source path at index `0` and the destination path at index `1`:

```text
copy ./report.csv ./backup/report.csv
```

Positional arguments fit short data that has a natural order and is usually required by the task. When a command has many optional parameters or the order can easily cause confusion, use `@Option` so callers explicitly state the meaning of each value.

## 1. What Is a Positional Argument?

A command line has two main types of data:

- **Positional argument:** a value identified by position, e.g., the source and destination filenames in `copy source.txt destination.txt`.
- **Named option:** a value identified by name, e.g., `--format=csv` or `--force=true`.

In Spring Shell, `@Argument` declares a positional argument; `@Option` declares a named option. Positional arguments are usually concise and quick to type, while named options are self-documenting and easier to read when a command has many parameters.

| Invocation | Parameter type | Meaning |
|---|---|---|
| `copy source.txt destination.txt` | Two positional arguments | Values assigned by positions 0 and 1 |
| `copy --source=source.txt --destination=destination.txt` | Two named options | Values assigned by option name |
| `copy source.txt destination.txt --overwrite` | Positional arguments combined with an option | Paths assigned by position, overwrite flag assigned by name |

Spring Shell allows mixing options and arguments in the same invocation. Options can appear before, between, or after positional arguments without changing the indices of positional arguments.

## 2. Declaring `@Argument(index = 0)`

`@Argument` is placed on a command method parameter. `index` is a required attribute used to specify the position of the value. You can add `description` to explain it to users and `defaultValue` if you want a default value when the user omits the argument.

Example command greeting a user:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(name = "greet", description = "Greet a person")
    public String greet(
            @Argument(
                    index = 0,
                    description = "Name of the person",
                    defaultValue = "world"
            ) String name) {
        return "Hello " + name;
    }
}
```

Result:

```text
shell:>greet Alice
Hello Alice

shell:>greet
Hello world
```

In this example, `Alice` is the first positional argument and is bound to `name`. When no argument is passed, Spring Shell uses `defaultValue` which is `world`.

Key attributes of `@Argument` in Spring Shell 4.x:

| Attribute | Role |
|---|---|
| `index` | Positional index of the argument; starts at `0` |
| `description` | Describes the argument in help output |
| `defaultValue` | Value used when the argument is omitted |

`@Argument` does not have a `required` attribute like `@Option`. If a command needs input data, design the invocation and default values clearly, then verify missing-argument behavior using help and command tests. Do not use an arbitrary default just to avoid missing-data errors.

## 3. Declaring Multiple Positional Arguments

When a command needs multiple values in a fixed order, declare an `@Argument` for each parameter and assign indices increasing from `0`.

Example file copy command:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class FileCommands {

    @Command(name = "copy", description = "Copy a file")
    public String copy(
            @Argument(index = 0, description = "Source file path") String source,
            @Argument(index = 1, description = "Destination file path") String destination,
            @Option(longName = "overwrite", description = "Replace destination if it exists")
            boolean overwrite) {

        return "Copy " + source + " to " + destination
                + "; overwrite=" + overwrite;
    }
}
```

Invoke the command:

```text
shell:>copy ./report.csv ./backup/report.csv
Copy ./report.csv to ./backup/report.csv; overwrite=false

shell:>copy ./report.csv ./backup/report.csv --overwrite
Copy ./report.csv to ./backup/report.csv; overwrite=true
```

Positional argument mapping:

| Index | Value passed by user | Java parameter |
|---:|---|---|
| `0` | `./report.csv` | `source` |
| `1` | `./backup/report.csv` | `destination` |

`--overwrite` is a named option, not a positional argument. It does not occupy index `0` or `1`.

## 4. Indices Are Counted on Positional Arguments, Not All Tokens

A common mistake is counting every token after the command name and using that number as the index. Spring Shell assigns indices across positional arguments, excluding the command name, subcommand, or values already recognized as options.

With the `copy` command above, the following three invocations represent the same data:

```text
copy source.txt destination.txt --overwrite
copy --overwrite source.txt destination.txt
copy source.txt --overwrite destination.txt
```

In all three cases:

- `source.txt` is still argument index `0`.
- `destination.txt` is still argument index `1`.
- `--overwrite` is still the `overwrite` option.

Therefore, do not assign index `1` to `destination` merely because an option appears before or after it. Determine indices strictly from the order of positional values after the parser has recognized named options.

Spring Shell 4 supports long options like `--format=csv` or `--format csv`, and short options like `-f=csv` or `-f csv`. For boolean options, version 4.0.4 allows flag form `--overwrite` to set the value to `true`, or passing `--overwrite=false` explicitly. Non-boolean options require a value.

## 5. Combining `@Argument` with `@Option`

A practical command often has a few core arguments and several options that adjust behavior. You can use `@Argument` for primary data, and `@Option` for format, mode, flags, or limits.

Report export example:

```java
@Component
public class ReportCommands {

    @Command(name = "export-report", description = "Export a report")
    public String export(
            @Argument(index = 0, description = "Report identifier") String reportId,
            @Option(longName = "format", defaultValue = "csv",
                    description = "Output format") String format,
            @Option(longName = "include-header", description = "Include column headers")
            boolean includeHeader) {

        return "Exporting " + reportId + " as " + format
                + "; includeHeader=" + includeHeader;
    }
}
```

Invocations:

```text
export-report monthly-sales
export-report monthly-sales --format=json
export-report --include-header monthly-sales --format=csv
```

`monthly-sales` is always assigned to `reportId`, whether options appear before or after it. `format` defaults to `csv`; `includeHeader` is a boolean option.

Keep positional arguments for primary values users can predict from the command name. Choices that modify execution should be named options because option names make invocations easier to read.

## 6. Arguments with Spaces and Quotes

Spring Shell splits an input line into words based on whitespace. If a positional argument contains spaces, wrap the entire value in single quotes or double quotes.

Example:

```text
shell:>greet "Nguyen Van An"
Hello Nguyen Van An

shell:>copy "./reports/final report.csv" "./backup/final report.csv"
```

Quotes are used to group values and do not become part of the string after parsing. You can use one type of quote inside the other:

```text
shell:>greet "An 'The Builder' Nguyen"
shell:>greet 'An "The Builder" Nguyen'
```

If you need to include the same quote character being used inside the value content, escape it with a backslash. A literal backslash inside a quoted value also needs escaping according to Spring Shell syntax.

Note: quoting syntax at the Spring Shell prompt belongs to Spring Shell's parser. When running the application from Bash, PowerShell, or `cmd.exe`, the OS shell may process quotes before Java receives the application arguments. Test interactive and non-interactive modes separately when commands accept complex strings.

## 7. Choosing the Right Java Type for Positional Arguments

Values entered from the terminal start as text. Spring Shell converts those values to Java parameter types during command binding. Choose parameter types matching the data semantics so business code receives clear values.

Example:

```java
@Command(name = "user-show", description = "Show a user")
public String showUser(
        @Argument(index = 0, description = "Numeric user identifier") long userId) {
    return "User id: " + userId;
}
```

Invocation:

```text
user-show 42
```

Spring Shell converts the token `42` into a `long` value before calling the method. If the user passes `abc`, conversion fails and the command does not receive a valid `long`.

Some common type choices:

| Java type | Suitable data | Example |
|---|---|---|
| `String` | Names, codes, or free-form text | `greet Alice` |
| `long`, `int` | Integers or numeric identifiers | `user-show 42` |
| `double`, `BigDecimal` | Measurements or decimal values | `discount-set 12.5` |
| `Path` | File or directory paths, when a suitable converter is available | `copy ./in.txt ./out.txt` |
| `enum` | Finite set of application values | `deploy staging` |

For data with complex business formats, you can accept `String` and then parse and validate it in a service or use an appropriate converter. Avoid putting too much conversion logic and business rules inside the command method.

## 8. Distinguishing `@Argument` and `@Arguments`

Spring Shell 4 has two similarly named annotations with different purposes:

| Annotation | Used for | Parameter type |
|---|---|---|
| `@Argument(index = n)` | A single positional argument at a specific index | A single type such as `String`, `long`, `Path` |
| `@Arguments` | A set of positional arguments collected into the same parameter | Array or collection such as `String[]`, `List<String>`, `Set<String>` |

Example using `@Arguments` to accept multiple names:

```java
@Command(name = "greet-many", description = "Greet several people")
public String greetMany(
        @Arguments(description = "Names to greet") List<String> names) {
    return "Hello " + String.join(", ", names);
}
```

Invoke command:

```text
greet-many Alice Bob Carol
Hello Alice, Bob, Carol
```

By default, `@Arguments` collects all remaining positional tokens into the array or collection. Starting in Spring Shell 4.0.2, `@Arguments` has an `arity` attribute to cap the maximum number of tokens collected:

```java
@Command(name = "sum-pair", description = "Sum two values")
public int sumPair(@Arguments(arity = 2) int[] numbers) {
    return numbers[0] + numbers[1];
}
```

`arity = 2` caps the number of arguments collected into that parameter at a maximum of two. It is not a `required` attribute or a guarantee that two values are always validated in every case. If business logic requires exactly two values, validate the element count before accessing them or declare two separate `@Argument` parameters with indices `0` and `1`.

When two fixed values like source and destination are needed, two separate `@Argument` parameters usually express intent more clearly. When the number of values varies, use `@Arguments`.

## 9. When to Use Positional Arguments?

Positional arguments keep commands concise, but callers must remember their order. Use them when that order is natural and unlikely to change.

**Use `@Argument` when:**

- The command has one or two core values, e.g., `copy source destination`.
- The data order is obvious and familiar to users.
- The command name already provides enough context to understand each position's meaning.
- Values are frequently used in short scripts without many variations.

**Use `@Option` when:**

- The command has many parameters or values whose order is easy to mix up.
- A value is optional or may appear in different places in an invocation.
- The task has multiple modes, formats, filters, or control flags.
- You want invocations to remain readable when commands have subcommands.

For example, `user-update 42 Alice active` forces users to remember three positions. The invocation `user-update --id=42 --name=Alice --status=active` is longer but self-describing, easier to review in logs, and less affected when new options are added.

Spring Shell recommends preferring named options whenever possible to reduce ambiguity, especially when commands have subcommands.

## 10. Common Errors When Using `@Argument`

| Symptom | Cause | Solution |
|---|---|---|
| Two values assigned to the wrong parameters | Wrong index declared or user typed them out of order | Start at index `0`, increment sequentially, and describe each position |
| Options shift the index | Confusing options with positional arguments | Remember indices count only positional arguments |
| Argument omitted yet command receives unwanted value | Inappropriate `defaultValue` or missing absence check | Choose a domain-meaningful default and test the omitted case |
| Value with spaces gets split into multiple parts | Positional value was not quoted | Use single or double quotes on the input line |
| `abc` fails to bind to a `long` parameter | Text value cannot convert to the target type | Validate format and display a clear error message |
| Using `@Argument` for a long list | One parameter is designed for a single position | Use `@Arguments` with an array or collection |
| Using `@Arguments(arity = 2)` yet accessing the second element when only one value arrives | `arity` is a maximum limit, not a minimum count guarantee | Check collection size or use two fixed `@Argument` parameters |
| Help does not explain positional inputs clearly | Missing `description` on `@Argument` | Add descriptions for each position |

## 11. Testing Commands with Positional Arguments

When testing, do not verify only valid inputs. Cover option combinations, token ordering, and boundary data.

For the command `copy source destination --overwrite`, test:

1. Passing both paths with no options.
2. Passing the option before both positional arguments.
3. Passing the option between the two positional arguments.
4. Passing path values containing spaces inside quotes.
5. Omitting a positional argument and confirming default behavior or appropriate error.
6. Passing a wrong-typed value if the parameter is not `String`.
7. Checking that `help` displays clear descriptions for each position.

Example invocation matrix:

| Invocation | What to verify |
|---|---|
| `copy in.txt out.txt` | `source=in.txt`, `destination=out.txt`, `overwrite=false` |
| `copy --overwrite in.txt out.txt` | Option does not consume an argument index |
| `copy in.txt --overwrite out.txt` | Interleaved option does not alter index mapping |
| `copy "final report.csv" "backup report.csv"` | Each path with spaces remains a single argument |
| `copy in.txt` | Missing destination argument is handled according to command design |

For Spring Shell integration tests, use the test client for the matching version to run commands and assert output or error states. Test non-interactive mode separately if commands are called from scripts or process arguments; how a runner receives `String[]` may differ from the interactive prompt parser path.

## 12. Checklist for Declaring `@Argument`

- [ ] Identified which inputs are positional arguments and which are named options.
- [ ] Every `@Argument` has a required `index` starting from `0`.
- [ ] Indices increment in the order users enter the inputs.
- [ ] Indices count only positional arguments, not options or command names.
- [ ] Every argument has a `description` clear enough for help to explain its position.
- [ ] `defaultValue` is used when a sensible fallback exists.
- [ ] Appropriate Java types are chosen and data conversion is tested.
- [ ] Values containing spaces are quoted using proper Spring Shell syntax.
- [ ] `@Arguments` is used for multi-element value sets instead of forcing `@Argument` to take a list.
- [ ] Tested missing/extra counts, option and positional argument ordering, and wrong-type inputs.
- [ ] Preferred `@Option` where positional use could cause ambiguity.

## References

1. [Spring Shell 4 – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html) – declaring `@Argument`, `@Arguments`, `@Option`, indices, token ordering, quoting, and escaping.
2. [Spring Shell 4 – `@Argument` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html) – `index`, `description`, and `defaultValue` attributes.
3. [Spring Shell 4 – `@Arguments` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Arguments.html) – positional argument collections and `arity` attribute.
4. [Command Line Interface Guidelines](https://clig.dev/) – recommendation to use named options when positional arguments can cause ambiguity.

Use `@Argument(index = n)` for single values with a natural order, indexed from `0` and describing each position. When a command starts accumulating variations or hard-to-remember ordering, move controlling values to `@Option`; when needing multiple positional values, use `@Arguments` with a suitable collection or array.
