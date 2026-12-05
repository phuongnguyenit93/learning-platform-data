# Arrays, Collections, and Splitting Multiple Values

A Spring Shell command can accept multiple values in two primary ways: collecting multiple positional arguments into an array or Collection with `@Arguments`, or accepting a single string from an option and splitting that string by an agreed-upon delimiter.

These two approaches solve different needs. `@Arguments` collects multiple tokens entered by the user on the command line; string splitting processes a single value whose content looks like `backend,urgent,release`. Choosing the right approach keeps the CLI contract clear, easy to test, and convenient in scripts.

This lesson uses declarative annotations from Spring Shell 4.x, with APIs verified against the 4.0.4 documentation.

## 1. When Do You Need Multiple Values?

A command usually accepts a single option or argument, such as a project name or a user ID. Certain operations need multiple elements:

- Sending notifications to multiple recipients.
- Attaching multiple labels to an issue.
- Selecting multiple product codes to export data.
- Performing calculations over a sequence of numbers.
- Accepting multiple input files in a single run.

For example, a user wants to pass three project names:

```text
project export alpha beta gamma
```

Or wants to pass a list of labels via an option:

```text
issue create --tags=backend,urgent,release
```

In the first command, the values are multiple positional tokens. In the second command, the `tags` option receives a single comma-containing string; the application splits that string into a list of labels.

## 2. Using @Arguments to Collect Multiple Positional Arguments

Spring Shell 4.x provides the `@Arguments` annotation for method parameters of array or Collection types. The framework collects the command's remaining argument tokens and converts them into elements of that parameter.

Example using an array:

```java
import java.util.Arrays;

import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class ProjectCommands {

    @Command(
        name = "project export",
        description = "Export data for multiple projects"
    )
    public String export(
            @Arguments(description = "Project codes to export")
            String[] projectCodes) {

        return "Exporting: " + Arrays.toString(projectCodes);
    }
}
```

User invokes:

```text
project export alpha beta gamma
```

The `projectCodes` parameter receives the array:

```text
["alpha", "beta", "gamma"]
```

`@Arguments` fits when a command needs to collect a variable number of arguments based on user input. For array types, use `Arrays.toString(...)` to display contents; concatenating an array directly to a string prints its type and reference address rather than its elements.

## 3. Using Collections Like List or Set

A parameter annotated with `@Arguments` can also use Collection types, such as `List<String>` or `Set<String>`.

Example using `List<String>`:

```java
import java.util.List;

import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class NotificationCommands {

    @Command(
        name = "notify",
        description = "Send notifications to multiple recipients"
    )
    public String notify(
            @Arguments(description = "Recipient list")
            List<String> recipients) {

        if (recipients.isEmpty()) {
            throw new IllegalArgumentException(
                "At least one recipient must be provided"
            );
        }

        return "Recipients: " + String.join(", ", recipients);
    }
}
```

Invocation:

```text
notify alice@example.com bob@example.com carol@example.com
```

Output:

```text
Recipients: alice@example.com, bob@example.com, carol@example.com
```

Choose the data type according to processing requirements:

| Parameter type | When suitable |
|---|---|
| `String[]` | Need a fixed-size array after receiving data or calling APIs requiring arrays |
| `List<String>` | Need to preserve input order and add, remove, or iterate elements |
| `Set<String>` | Need a unique set of elements without keeping duplicate values |

If the order entered by the user is meaningful, prefer an array or `List`. `Set` deduplicates elements according to element equality rules; do not choose `Set` if every occurrence of a value must be preserved.

## 4. Controlling Count with Arity

By default, `@Arguments` collects all remaining arguments of the command. The `arity` attribute lets you cap the maximum number of tokens collected into that parameter.

Example:

```java
@Command(name = "math sum-pair")
public double sumPair(
        @Arguments(arity = 2) double[] numbers) {

    if (numbers.length != 2) {
        throw new IllegalArgumentException(
            "Exactly two numbers must be passed"
        );
    }

    return numbers[0] + numbers[1];
}
```

Invocation:

```text
math sum-pair 12 30
```

Output:

```text
42.0
```

With `@Arguments(arity = 2)`, the framework collects at most two arguments for that parameter. `arity` is an upper limit on the number of collected arguments; if business logic requires exactly two values, the command should still verify the received element count.

The `arity` attribute was added in Spring Shell 4.0.2. If your project uses 4.0.0 or 4.0.1, check the API of your version before using this attribute.

### 4.1. Splitting Multiple Value Groups Using Multiple @Arguments Parameters

You can declare multiple `@Arguments` parameters when each parameter has its own arity limit. This is useful when a command accepts groups of values with different meanings.

Example computing the real part of the product of two complex numbers:

```java
import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class ComplexNumberCommands {

    @Command(name = "complex real-product")
    public double realPartOfProduct(
            @Arguments(arity = 2) double[] realParts,
            @Arguments(arity = 2) double[] imaginaryParts) {

        if (realParts.length != 2 || imaginaryParts.length != 2) {
            throw new IllegalArgumentException(
                "Must pass two real parts and two imaginary parts"
            );
        }

        return realParts[0] * realParts[1]
                - imaginaryParts[0] * imaginaryParts[1];
    }
}
```

Invocation:

```text
complex real-product 1 2 3 4
```

The first two elements go into `realParts`; the next two elements go into `imaginaryParts`. Output:

```text
-10.0
```

When using multiple `@Arguments` parameters, set explicit arities so boundaries between groups are unambiguous. Avoid letting multiple parameters try to collect all remaining arguments.

## 5. Combining @Arguments with @Option

Positional arguments and named options can appear together in the same command. Spring Shell allows options and arguments in various orders; `@Arguments` collects the remaining positional tokens.

Example allowing users to choose a notification channel and pass multiple recipients:

```java
import java.util.List;

import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class NotificationCommands {

    @Command(name = "notify")
    public String notify(
            @Option(
                longName = "channel",
                defaultValue = "email",
                description = "Notification channel"
            ) String channel,
            @Arguments(description = "Recipient list")
            List<String> recipients) {

        if (recipients.isEmpty()) {
            throw new IllegalArgumentException(
                "At least one recipient is required"
            );
        }

        return "Channel: " + channel
                + "; recipients: " + String.join(", ", recipients);
    }
}
```

Both of the following invocations work:

```text
notify --channel=email alice@example.com bob@example.com
notify alice@example.com bob@example.com --channel=email
```

`@Option` represents a named value; `@Arguments` represents positional values. Use options for settings with clear meanings such as delivery channel, format, or execution mode; use arguments for the primary list of elements the command operates on.

## 6. Splitting Multiple Values from a Single Option Using a Delimiter

Users do not always want to type every item as a separate token. Sometimes an option needs to receive a string containing multiple values, for example:

```text
issue create --tags=backend,urgent,release
```

In this case, `@Option` receives a single string value. The application splits the string by commas and converts it into a Collection.

In the Spring Shell 4.0.4 annotation API, `@Option` has no `arity` attribute. Do not copy `@ShellOption(arity = ...)` examples directly from the legacy model into 4.x `@Option`. For multiple positional arguments, use `@Arguments`; for an option holding a list inside a single string, accept `String` and split by a delimiter defined by your application.

Example:

```java
import java.util.ArrayList;
import java.util.List;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class IssueCommands {

    @Command(name = "issue create")
    public String create(
            @Option(longName = "tags", required = true)
            String rawTags) {

        List<String> tags = new ArrayList<>();

        for (String token : rawTags.split(",", -1)) {
            String tag = token.trim();

            if (tag.isEmpty()) {
                throw new IllegalArgumentException(
                    "Tags list must not contain empty elements"
                );
            }

            tags.add(tag);
        }

        return "Tags: " + String.join(", ", tags);
    }
}
```

Invocation:

```text
issue create --tags="backend, urgent, release"
```

After splitting and trimming leading/trailing whitespace, the application receives:

```text
["backend", "urgent", "release"]
```

In this example:

- `rawTags` is a single string passed by the parser to the option parameter.
- `split(",", -1)` splits the string by commas and preserves trailing empty elements so malformed input can be detected.
- `trim()` removes extra whitespace around each element.
- Checking `isEmpty()` catches inputs such as `backend,,release` or `backend,`.

Commas do not automatically turn a single option into multiple Java parameters. Splitting is an application-defined rule. If you choose a comma as the delimiter, state this clearly in the command's description or help so users know how to enter it.

## 7. Choosing an Appropriate Delimiter

A delimiter is a character or string that separates elements within a single value. Commas are usually easy to read, but they do not suit every kind of data.

| Delimiter | Example input | When suitable |
|---|---|---|
| Comma | `--tags=backend,urgent,release` | Short tag names containing no commas |
| Semicolon | `--paths=src;test;docs` | Data commonly contains commas internally |
| Colon | `--coordinates=10:20:30` | Fixed-structure strings containing no colons |
| Whitespace tokens | `command one two three` | Want each element as a separate argument; use `@Arguments` |

Do not pick a delimiter merely because it is easy to type. Consider whether real data might contain that delimiter. If element values can contain the delimiter itself, define an escape rule or use a structured format such as JSON.

Note that `String.split()` takes a regular expression, not a literal character delimiter. For delimiters with special meaning in regex such as a dot or vertical bar, use `Pattern.quote(delimiter)`:

```java
String[] values = rawValue.split(Pattern.quote(delimiter), -1);
```

This snippet requires importing `java.util.regex.Pattern`. For commas or semicolons, you can pass them directly to `split()` as in the previous examples.

### 7.1. Limitations of Simple Splitting

For example, `--tags=backend,urgent,release` can be split with `split(",")` because no tag contains a comma. However, if a valid value is `"customer, priority"`, simple splitting breaks it into two elements.

Command parser quotes only preserve whitespace inside a single option value; they do not automatically turn commas into an escapable delimiter. If you need to support delimiters inside data values, design a clear format, such as:

- Using a JSON array: `--tags='["backend","customer, priority"]'`.
- Using a different delimiter that the data does not use.
- Defining an escape syntax and writing a parser for that format.

With JSON, the application must parse the string with a JSON library and handle format errors. Do not use `split(",")` for nested formats or formats with complex escaping rules.

## 8. Distinguishing Multiple Tokens from a Delimiter-Separated String

The two commands below can represent the same list, but their input contracts differ:

```text
project export alpha beta gamma
project export --codes=alpha,beta,gamma
```

| Criterion | `@Arguments` | Option with delimiter |
|---|---|---|
| Input | Multiple positional tokens | Single option string |
| Declaration | `@Arguments String[]` or Collection | `@Option String` |
| Element splitting | Spring Shell collects tokens | Application splits string itself |
| Preserves order | Yes with array/List | Yes if application uses List |
| Empty element check | Check Collection after binding | Check after splitting |
| Data containing delimiter | Unrelated to string delimiter | Needs escape rule or another format |

Choose `@Arguments` when each element is naturally a token. Choose a delimiter when you want to pass an entire list through a single option, especially when that option is part of command configuration.

## 9. Using Quotes When Elements Contain Spaces

Spring Shell splits input into words based on whitespace. If an element contains spaces, wrap that element in single or double quotes.

Example using `@Arguments List<String>`:

```text
notify "Alice Nguyen" "Bob Tran"
```

The received list contains two elements:

```text
["Alice Nguyen", "Bob Tran"]
```

Example using an option containing a delimited string:

```text
issue create --tags="backend, customer priority, release"
```

After the parser strips the outer quotes, the option value is:

```text
backend, customer priority, release
```

The application splits on commas into three elements, where `customer priority` stays a single tag. Quotes preserve whitespace; the delimiter determines element boundaries.

## 10. Validation and List Processing

After receiving an array or Collection, the application still needs to enforce data rules:

- Can the list be empty?
- Is there a maximum element count limit?
- Are duplicate elements allowed?
- Should leading/trailing whitespace be trimmed?
- Should each element's format be validated?
- Should elements be verified to exist in the system?

Example validating a list of project codes:

```java
private void validateProjectCodes(List<String> codes) {
    if (codes.isEmpty()) {
        throw new IllegalArgumentException(
            "At least one project must be selected"
        );
    }

    if (codes.size() > 20) {
        throw new IllegalArgumentException(
            "At most 20 projects may be selected"
        );
    }

    for (String code : codes) {
        if (code.isBlank()) {
            throw new IllegalArgumentException(
                "Project code must not be blank"
            );
        }
    }
}
```

For lists parsed via delimiters, check for empty elements right after splitting. For `@Arguments`, check Collection size before calling the business service.

Do not enforce element count rules only in the command handler if that rule must also hold when the use case is invoked from a REST API or background job. Important business rules belong in the application service or domain layer.

## 11. Common Mistakes

**Using @Argument instead of @Arguments.** `@Argument` maps a single argument position; `@Arguments` collects multiple arguments into an array or Collection.

**Declaring @Arguments with a non-array, non-Collection type.** The parameter must be an array or Collection type, such as `String[]`, `List<String>`, or `Set<String>`.

**Forgetting that @Arguments defaults to collecting all remaining arguments.** If the command has other argument groups, set `arity` explicitly to define boundaries.

**Mistaking arity for both a minimum and maximum count.** In the 4.x `@Arguments` API, `arity` specifies the maximum count collected into that parameter. If an exact count is required, check size after binding.

**Expecting a single option to automatically split into a Collection.** `@Option` accepts a value per the option contract. If the user passes `--tags=a,b,c`, the application must define how to split the string into a list.

**Using split(",") without handling empty elements.** Inputs like `a,,b,` can produce invalid data. Use `split(",", -1)` to keep empty elements and validate them.

**Not handling elements that contain the delimiter.** If data may contain commas, a simple delimiter breaks intended boundaries. Use escaping or a structured format.

**Using Set when order matters.** `Set` is appropriate for deduplication; if user-entered order must be preserved, use an array or `List`.

**Not checking for empty or overly long lists.** A Collection can be syntactically valid yet invalid according to business rules. Define bounds and display clear error messages.

## 12. Checklist for Designing Multi-Value Commands

- [ ] Use `@Arguments` for multiple positional arguments.
- [ ] Choose array, List, or Set based on ordering and uniqueness requirements.
- [ ] Set `arity` when limiting token counts per argument group.
- [ ] Remember that `arity` on `@Arguments` is a maximum limit.
- [ ] Use `@Option` for named configuration.
- [ ] If an option holds a list in a single string, document the delimiter clearly.
- [ ] Split strings and check for empty elements, whitespace, and duplicates.
- [ ] Use quotes for elements containing spaces.
- [ ] Define escaping or a structured format if elements may contain the delimiter.
- [ ] Validate element counts and business rules before invoking services.
- [ ] Use named options when needed to avoid confusion with positional arguments.

## 13. Official References

- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): declaring options, arguments, `@Arguments`, arity, token ordering, quoting, and escaping.
- [Spring Shell 4.0.4 — Arguments API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Arguments.html): supported parameter types, arity limit, and description.
- [Spring Shell 4.0.4 — Option API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html): option names, required, and default value.

When a command needs multiple values, determine whether the user is passing multiple tokens or a single string containing a list. `@Arguments` handles the former by binding tokens into an array or Collection; a delimiter handles the latter and must be split and validated by the application according to an explicit convention.
