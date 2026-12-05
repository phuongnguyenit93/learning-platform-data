# `@Argument` and `@Arguments` for Positional Arguments in Spring Shell 4.x

A command-line command typically accepts two kinds of inputs: named options such as `--format json` and positional arguments such as `copy source.txt backup/source.txt`. Spring Shell 4.x uses `@Option` to declare named options, `@Argument` to accept a single positional argument at a specified index, and `@Arguments` to gather multiple positional arguments into an array or collection.

`@Argument` and `@Arguments` serve two distinct needs. Use `@Argument` when each position carries its own specific meaning, such as the source and destination of a copy operation. Use `@Arguments` when a command takes a list of values sharing the same role, such as multiple file names or multiple user names. This lesson builds examples around Spring Shell 4.x's new annotation model.

## 1. Identifying the Spring Shell 4 Annotation Model

Spring Shell 4 removed the legacy annotations `@ShellComponent`, `@ShellMethod`, `@ShellOption`, and related annotations. The new declaration model uses `@Command`, `@Option`, `@Argument`, `@Arguments`, and companion annotations in `org.springframework.shell.core.command.annotation`.

In a Spring Boot application, methods annotated with `@Command` must live inside a Spring-managed bean, usually a class annotated with `@Component`. `@Command` is placed on methods to declare commands; do not place `@Command` on a class as seen in some older Spring Shell 3 examples. When using Spring Boot, command scanning is auto-configured.

Example 4.x command skeleton:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class GreetingCommands {

    @Command(name = "hello", description = "Greet a person")
    public String hello(
            @Argument(index = 0, description = "Name of the person to greet") String name) {
        return "Hello, " + name + "!";
    }
}
```

This example declares a command named `hello` with one positional argument at index `0`. It can be invoked as:

```text
hello Ada
```

The result is a greeting for Ada. Examples in this lesson use Spring Shell 4's annotation package and do not mix annotations from the legacy model.

## 2. Distinguishing Positional Arguments and Named Options

Positional arguments are identified by the order in which they appear in the argument list. Callers do not need to write a name for each value. Named options are identified by short or long names, letting callers state intent explicitly and typically reorder options without affecting parameter binding.

| Type | Example | Annotation | Characteristics |
| --- | --- | --- | --- |
| Single positional argument | `copy source.txt backup.txt` | `@Argument` | Meaning is determined by position |
| Multiple positional arguments | `delete a.txt b.txt c.txt` | `@Arguments` | Gathers multiple tokens into an array or collection |
| Named option | `--overwrite true` | `@Option` | Explicitly named; can appear before or after arguments |

Positional arguments suit primary, concise values with a natural order, such as `source` then `destination`, or a list of files to process. When a command has many optional parameters, easily confused meanings, or frequent extensions, prefer named options. CLI design guidelines also recommend limiting positional arguments where they might introduce ambiguity, especially with subcommands.

## 3. Using `@Argument` for Specific Positions

`@Argument` marks a method parameter as a positional argument of the command. The annotation requires the `index` attribute, a zero-based position in the positional argument list. It also provides `description` to describe the argument and `defaultValue` to specify a fallback value.

Example file copy command:

```java
@Component
public class FileCommands {

    @Command(name = "copy-file", description = "Copy a file to a destination")
    public String copyFile(
            @Argument(index = 0, description = "Source file path") String source,
            @Argument(index = 1, description = "Destination file path") String destination,
            @Option(longName = "overwrite", defaultValue = "false") boolean overwrite) {

        // Call service to validate files and perform the copy.
        return "Requested copy of " + source + " to " + destination
                + "; overwrite=" + overwrite;
    }
}
```

Invocations:

```text
copy-file report.txt archive/report.txt
copy-file --overwrite true report.txt archive/report.txt
copy-file report.txt archive/report.txt --overwrite=true
```

In all three invocations, `report.txt` remains the argument at index `0`, and `archive/report.txt` remains at index `1`. The `--overwrite` option does not consume a slot in the positional argument list. Spring Shell 4 allows options and arguments to appear in different orders on the command line.

If an argument at `index = 0` or `index = 1` is omitted and has no default value, the command lacks the data needed to run. Document this clearly in help and test missing-argument cases.

## 4. Default Values for `@Argument`

When a trailing argument can be omitted, you can set `defaultValue`. Example command greeting a user with a default name:

```java
@Component
public class GreetingCommands {

    @Command(name = "greet", description = "Greet a person")
    public String greet(
            @Argument(index = 0,
                    description = "Name of the person to greet",
                    defaultValue = "friend") String name) {
        return "Hello, " + name + "!";
    }
}
```

It can be called as:

```text
greet
greet Minh
greet "Nguyen An"
```

The first invocation uses the default value `friend`; the second and third use the caller-supplied values. For strings containing spaces, wrap the entire value in quotes so the parser treats it as a single token. Spring Shell supports single and double quotes; surrounding quotes are stripped from the value after parsing.

Do not casually assign default values to arguments whose omission could trigger destructive or unintended actions. For delete, overwrite, or deployment operations, require users to supply the necessary input explicitly and consider adding a dedicated confirmation option.

## 5. Using `@Arguments` to Accept a List

`@Arguments` marks a parameter that accepts multiple positional arguments. The parameter type must be an array or collection, such as `String[]`, `List<String>`, or another suitable collection. If `arity` is not specified, the annotation collects all remaining argument tokens into that parameter.

Example command greeting multiple people:

```java
@Component
public class GreetingCommands {

    @Command(name = "greet-many", description = "Greet multiple people")
    public String greetMany(
            @Option(shortName = 's', longName = "suffix", defaultValue = "!") String suffix,
            @Arguments String[] names) {

        if (names.length == 0) {
            return "Please provide at least one name.";
        }
        return "Hello, " + String.join(", ", names) + suffix;
    }
}
```

Sample invocations:

```text
greet-many Ada Grace Linh
greet-many --suffix "?" "Ada Lovelace" "Grace Hopper"
```

In the second example, the two names containing spaces are quoted, so each name stays a single argument. `@Arguments` receives the list of tokens after the parser splits the command line. For ordered lists, `List<String>` or arrays are usually preferable to `Set`, since `Set` deduplicates elements and does not always preserve order.

Because `@Arguments` greedily consumes all remaining tokens by default, place it thoughtfully in your command design. If a command needs an extra distinct positional argument after a list, consider using `arity` to cap the collected tokens or turning that extra input into a named option.

## 6. Limiting Count with `arity`

The `arity` attribute of `@Arguments` specifies the maximum number of tokens collected into that array or collection parameter. When omitted, the default allows collecting all remaining arguments. `arity` was added starting in Spring Shell 4.0.2.

Example using two numeric groups to compute the real part of the product of two complex numbers:

```java
@Component
public class MathCommands {

    @Command(name = "real-part", description = "Compute the real part of the product of two complex numbers")
    public double realPartOfProduct(
            @Arguments(arity = 2) double[] realParts,
            @Arguments(arity = 2) double[] imaginaryParts) {

        if (realParts.length != 2 || imaginaryParts.length != 2) {
            throw new IllegalArgumentException("Four values a b c d must be provided.");
        }

        // (a + bi)(c + di) has real part ac - bd.
        return realParts[0] * realParts[1]
                - imaginaryParts[0] * imaginaryParts[1];
    }
}
```

Invoke the command:

```text
real-part 1 2 3 4
```

The first group receives tokens `1` and `2`; the second group receives `3` and `4`. The result is `1 × 2 - 3 × 4 = -10`.

Keep in mind: `arity` is documented as the maximum count to collect. Do not treat it as a guarantee that the user actually supplied that many tokens. If business logic requires exact N values, verify collection/array length before indexing elements. Test both fewer-than-expected and extra-token inputs to ensure the parser distributes tokens as intended.

## 7. Indexing and Command-Line Parsing Rules

Spring Shell 4 indexes positional arguments starting from `0`, counting only positional arguments in the list—excluding the command name, subcommand name, and option values. For example:

```text
copy-file --overwrite true "report final.pdf" archive/report.pdf
```

In the command above:

- `--overwrite` is a named option; `true` is the option's value.
- `report final.pdf` is the positional argument at index `0`.
- `archive/report.pdf` is the positional argument at index `1`.

The parser supports long options `--key=value` or `--key value`, and short options `-k=value` or `-k value`. Options and arguments can appear in various orders. However, whenever an option is specified, it always requires a value, even for boolean options. Thus, use `--overwrite true` or `--overwrite=false`; do not assume bare `--overwrite` acts as a toggle flag. Short options also cannot be bundled like `-abc`.

For strings containing spaces, use single or double quotes:

```text
search-files "annual report" "final version"
```

If a value needs to contain the surrounding quote character itself, escape it with a backslash per the parser's rules. Unbalanced quotes cause the command line to be rejected. When writing README examples, test the syntax in the actual shell so you do not confuse Bash or PowerShell quoting rules with Spring Shell's internal parser.

## 8. Choosing `@Argument` vs. `@Arguments`?

Decide based on the semantics of the data the command accepts:

| Need | Recommended Declaration | Reason |
| --- | --- | --- |
| One value with a distinct role | `@Argument(index = 0)` | Fixed position, dedicated description |
| Two values: source and destination | Two `@Argument` parameters with index `0`, `1` | Each position has a distinct meaning |
| List of files to delete | `@Arguments List<String>` | Values share the same role with variable count |
| A bounded group | `@Arguments(arity = N)` | Collects at most N tokens into the group |
| Multiple positional groups with clear boundaries | Multiple `@Arguments` with matching `arity` | Each group consumes a contiguous slice of tokens |
| Optional values or multiple parameters of the same type | `@Option` | Option names clarify intent and avoid order dependence |

Avoid using positional arguments for a command with too many strings or numbers of the same type. For example, `deploy app staging 3 true` is harder to read than `deploy --app app --environment staging --replicas 3 --dry-run true`. Named options make commands clearer for users, help text, and scripts.

Exercise extra caution with subcommands. When commands span multiple levels like `remote add` and `remote remove`, a sequence of tokens can mean different things across subcommands. Use named options for potentially ambiguous values and document each command's synopsis clearly.

## 9. Data Types and Validation

Arguments begin as text tokens. Spring Shell leverages type conversion to bind tokens to each parameter's Java type. For instance, `@Argument(index = 0) long id` receives a numeric value; `@Arguments List<String>` receives a list of strings. For complex types or custom converters, verify the application's conversion service configuration.

Successful type conversion does not mean the data is valid for business rules. For example, `-5` converts to an `int` cleanly yet is not a valid file count. Validate domain conditions before calling services:

```java
@Component
public class BatchCommands {

    @Command(name = "repeat", description = "Repeat a message")
    public String repeat(
            @Argument(index = 0, description = "Repeat count") int count,
            @Argument(index = 1, description = "Message") String message) {

        if (count < 1 || count > 20) {
            throw new IllegalArgumentException("count must be between 1 and 20.");
        }
        if (message == null || message.isBlank()) {
            throw new IllegalArgumentException("message must not be blank.");
        }

        return String.join(System.lineSeparator(),
                java.util.Collections.nCopies(count, message));
    }
}
```

In real applications, critical business rules must also be enforced in the service or domain layer so non-CLI entry points remain protected too. Error messages should state the parameter name or position, expected values, and accepted bounds.

With `@Arguments`, check element counts before accessing the array or collection. With file lists, also validate each path, access permissions, and duplicate filename handling. Never assume the parser has checked those conditions.

## 10. Help and Command Documentation

Descriptions in `@Command` and `@Argument` help users understand both the command's purpose and the role of each positional slot. Use clear argument names in descriptions, explain ordering, and provide examples including values with spaces.

Help output should make usage clear to the user:

```text
copy-file <source> <destination> [--overwrite <value>]

Arguments:
  source       Source file path
  destination  Destination file path

Options:
  --overwrite  Allow overwriting the destination file (default false)
```

Actual help formatting is generated by Spring Shell and may vary across versions or renderers. Run `help copy-file` inside the application to check the synopsis produced from annotation metadata. If help does not communicate every rule clearly enough, expand the command description and usage examples.

For `@Arguments`, support for declaring `description` varies by version: the `description` attribute on `@Arguments` was added in 4.0.4. If your project uses stable 4.0.3, do not use that attribute in source code since the API does not exist in that release. You can describe the list in `@Command(description = ...)` or `help` until upgrading to a version that supports it.

## 11. Testing Argument Binding

Test both the Java method and how Spring Shell parses the command line. A unit test calling the Java method directly only tests method logic; it does not verify index mapping, parsing, quoting, or annotation binding.

Important test cases:

| Category | Test Case |
| --- | --- |
| `@Argument` | Pass all positions and confirm each parameter receives the expected token |
| Index | Omit an argument, swap argument order, and verify error or expected result |
| Default value | Omit an argument with a default and confirm fallback behavior |
| `@Arguments` | Pass zero elements, one element, and multiple elements |
| `arity` | Pass fewer than, exact, and more than the capped token count |
| Interleaved options | Place options before, between, and after positional arguments |
| Quoting | Strings with spaces, quotes, and escaped characters |
| Conversion | Valid numbers, malformed numbers, and custom types |
| Validation | Values that convert cleanly yet violate business rules |

In integration tests, start the Spring context and execute commands using the test support provided by your Spring Shell version. Assert both output contents and parser errors. You can add end-to-end tests running the executable JAR to confirm how users actually invoke commands from a terminal.

For positional argument lists, verify element ordering after binding. When a command processes multiple files, use test fixtures with distinct filenames to catch cases where the parser misgroups or reorders tokens.

## 12. Common Errors

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Using `@ShellComponent` or `@ShellMethod` in Spring Shell 4 | Using removed legacy annotations | Switch to `@Component` and `@Command` on methods |
| Missing `index` when declaring `@Argument` | `index` is a required attribute | Declare zero-based `index` starting from `0` |
| Arguments bound to wrong positions | Assuming options or option values consume indices | Count only positional arguments; verify actual syntax |
| One `@Arguments` swallows all remaining tokens | `arity` omitted, so it collects all remaining tokens by default | Use `arity` (4.0.2+) or turn trailing inputs into named options |
| Array index out-of-bounds error | Actual token count was lower than assumed | Check length before indexing |
| Space-separated string split into multiple elements | Value not wrapped in quotes | Wrap in single or double quotes |
| `@Arguments(arity = ...)` fails to compile | Running Spring Shell 4.0.0 or 4.0.1 | Upgrade to 4.0.2+ or redesign the command without `arity` |
| `@Arguments(description = ...)` fails to compile | API introduced in 4.0.4 | Omit the attribute or upgrade to a supporting version |

When troubleshooting binding errors, inspect the Spring Shell version, parameter types, indices, command syntax, and `help` output. Avoid patching around the issue by adding ad-hoc options if the underlying problem is positional argument order or count.

## 13. Capstone Practice Exercise

Build a file-management command group meeting these requirements:

1. Create `copy-file` accepting `source` at index `0`, `destination` at index `1`, and option `--overwrite`.
2. Create `delete-files` accepting multiple paths via `@Arguments List<String>` or `String[]`.
3. Create `greet` accepting one `name` argument with a default value.
4. Create `real-part` using two `@Arguments(arity = 2)` groups to accept four numbers and compute the real part of the product of two complex numbers.
5. Validate paths, argument counts, and permissions in the appropriate layer before modifying files.
6. Add command descriptions, per-argument descriptions, and examples with space-containing strings.
7. Write unit tests for logic and integration tests for binding, default values, arity, interleaved options, and quoting.

Upon completion, you should be able to explain why `@Argument` needs `index`, why `@Arguments` takes a collection, how `arity` bounds token collection, and when to convert a positional argument into a named option.

## 14. Completion Criteria

| Competency | Criterion |
| --- | --- |
| 4.x model | Uses `@Command` on Spring bean methods with annotations from the right package |
| Single argument | Declares 0-based indices and clearly describes each position's meaning |
| Default values | Omits optional arguments and receives the expected fallback |
| Argument lists | Binds multiple tokens into arrays or collections in order |
| Arity | Understands token bounds and validates element counts per business rules |
| Parser | Handles interleaved options, quoting, and escaping properly |
| CLI design | Chooses positional arguments for clearly ordered data; uses options for easily confused inputs |
| Testing | Covers binding, conversion, defaults, arity, and error cases |

## References

- [Spring Shell 4.0.3 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell API — `@Argument`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Argument.html)
- [Spring Shell API — `@Arguments`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Arguments.html)
- [Spring Shell — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
