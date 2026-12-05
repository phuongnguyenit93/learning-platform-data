# Values Starting with a Hyphen and Negative Numbers

In Spring Shell, a leading hyphen in a token typically indicates an option: `-n` is the short form and `--name` is the long form. Consequently, when an option's value also starts with a hyphen, both readers and the parser can find it difficult to tell what is an option name and what is data.

The clearest way to write this is to attach the value to the option with an equals sign (`=`):

- Negative number: `--amount=-12`
- String starting with one hyphen: `--label=-draft`
- String starting with two hyphens: `--label=--dry-run`

Spring Shell supports both `--key=value` and `--key value`, but the equals-sign form is especially useful when the value itself starts with `-`. This lesson explains how to distinguish syntax from data, how to pass negative numbers and hyphen-prefixed strings, and which cases need testing against the parser.

## 1. Why can hyphens cause confusion?

In command-line syntax, hyphens are used to identify options:

| Form | Common meaning |
|---|---|
| `-n` | Short option |
| `--name` | Long option |
| `--name=Lan` | Option `name` with value `Lan` |
| `--name Lan` | Option `name` takes the value in the next token |

When the next token starts with a hyphen, such as `-12` or `--dry-run`, that token looks like another option. This is especially common when the value is:

- A negative number like `-1`, `-12`, `-3.5`.
- A flag or parameter name stored as a string like `--dry-run`, `--no-cache`.
- A filename or relative path starting with a hyphen like `-backup.csv`.
- A pattern, expression, or configuration string whose first character is `-`.

Distinguish two processing layers. First, the parser determines command and option structure; then Spring Shell converts the received value to a Java type such as `int`, `double`, or `String`. A numerically valid negative number can still cause confusion during syntax parsing if placed in an ambiguous position.

## 2. Option syntax supported by Spring Shell

Spring Shell 4's default parser supports long and short options:

| Form | Syntax | Example |
|---|---|---|
| Long option, value attached with equals sign | `--key=value` | `--name=Lan` |
| Long option, value in following token | `--key value` | `--name Lan` |
| Short option, value attached with equals sign | `-k=value` | `-n=Lan` |
| Short option, value in following token | `-k value` | `-n Lan` |

Options and arguments can appear in various orders. However, when a data token also begins with a hyphen, use the directly attached form with an equals sign to make the boundary between option name and value explicit.

Examples:

```text
--amount=-12
--label=--dry-run
-n=-draft
```

In each case, the parser identifies the left side of the equals sign as the option and the right side as the option's value. The hyphen inside the value no longer stands at the start of an independent token.

## 3. Passing negative numbers to numeric options

Suppose an application has a command accepting an `int` adjustment value:

```java
package com.example.projectcli.command;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class NumericCommands {

    @Command(
        name = "math adjust",
        description = "Display adjustment value"
    )
    public String adjust(
            @Option(longName = "amount", shortName = 'a', required = true)
            int amount) {
        return "amount = " + amount;
    }
}
```

You can invoke the command with a long or short option:

```text
math adjust --amount=-12
math adjust -a=-12
```

Result:

```text
amount = -12
```

The equals sign helps the parser bind `-12` to the `amount` option. Once the parser extracts the value, the type converter converts the string `"-12"` into the integer `-12`.

For `double`, the syntax is similar:

```text
math adjust --amount=-3.75
```

If you use the space-separated form `--amount -12`, the token `-12` looks like a short option under the parser's rules. Therefore, do not rely on this form when you need to guarantee a negative number is interpreted as data. Prefer `--amount=-12`.

### 3.1. Negative values must still satisfy business rules

The parser and type converter only determine syntax and data type. They do not decide whether negative numbers are allowed by business logic.

For example, one command may accept negative numbers to represent offsets or adjustments, while another may require a quantity greater than or equal to 0. If such a constraint exists, declare the corresponding validation:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class InventoryCommands {

    @Command(name = "inventory reserve")
    public String reserve(
            @Option(longName = "quantity", required = true)
            @jakarta.validation.constraints.Positive int quantity) {
        return "Reserved " + quantity;
    }
}
```

In this case, `--quantity=-2` follows valid syntax for an option with a negative value, yet is rejected by the validation rule because quantity must be positive. These are two distinct outcomes: a syntax error vs. a business data error.

## 4. Passing strings starting with one or two hyphens

For `String` options, a value starting with a hyphen remains valid data as long as it is explicitly attached to the option.

Example:

```java
@Component
public class LabelCommands {

    @Command(
        name = "label set",
        description = "Set label"
    )
    public String set(
            @Option(longName = "value", required = true)
            String value) {
        return "label = [" + value + "]";
    }
}
```

Invoke the command:

```text
label set --value=-draft
label set --value=--dry-run
```

Result:

```text
label = [-draft]
label = [--dry-run]
```

This is appropriate when the string value is a flag name, parameter name, or a string that must preserve its hyphen prefix. Do not strip the hyphen from the value merely to help the parser recognize it, as that alters the data received by the command.

Additional examples:

| Value to pass | Unambiguous invocation |
|---|---|
| `-draft` | `label set --value=-draft` |
| `--dry-run` | `label set --value=--dry-run` |
| `-backup.csv` | `label set --value=-backup.csv` |
| `--no-cache` | `label set --value=--no-cache` |

## 5. Values starting with a hyphen and containing spaces

If a value contains spaces, enclose the entire value in single or double quotes. This can be combined with the equals sign:

```text
label set --value="-draft mode"
label set --value='--dry run'
```

The parser strips the outer quotes, so the command receives these values:

```text
-draft mode
--dry run
```

Quotes keep spaces inside a value as a single unit. The equals sign binds the value to the option. Both mechanisms solve different problems and can be used together.

If you need to include quotes inside the value, use escape characters according to the parser's quoting rules. For instance, when the whole value is enclosed in double quotes, inner double quotes must be escaped with a backslash:

```text
label set --value="--message=\"draft\""
```

The string value received by the command is:

```text
--message="draft"
```

Escape rules should only be applied when actually necessary. For values with many quotes or backslashes, test the received result using a simple command before putting it into scripts.

## 6. Values starting with a hyphen in positional arguments

Positional arguments do not have an accompanying option name. For example, a command can declare:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class MathCommands {

    @Command(name = "math absolute")
    public int absolute(@Argument(index = 0) int value) {
        return Math.abs(value);
    }
}
```

An invocation like:

```text
math absolute 12
```

is clearly understood as the first positional argument. However, the token `-12` starts with a hyphen, matching the prefix of a short option under parser syntax.

Therefore, do not assume that:

```text
math absolute -12
```

will always be interpreted as a negative numeric argument. Test the parser's behavior and command configuration in your active Spring Shell version. If you can change the CLI contract, convert that value into a named option:

```text
math absolute --value=-12
```

and declare `@Option(longName = "value")` accordingly. Named options clearly show which parameter is receiving the data.

Do not assume that the `--` token always acts as an end-of-options marker in Spring Shell. `DefaultCommandParser`'s syntax documentation describes options and arguments but does not publish `--` as an end-of-options delimiter. If your application requires that rule, verify the specific parser or implement a custom `CommandParser`.

## 7. Distinguishing scenarios and how to handle them

| Scenario | Recommended syntax | Reason |
|---|---|---|
| Integer option taking a negative number | `--amount=-12` | Value is bound directly to the option |
| Floating-point option taking a negative number | `--ratio=-0.75` | Avoids leaving a negative token standalone |
| String option taking `-draft` | `--value=-draft` | Leading hyphen belongs to the data |
| String option taking `--dry-run` | `--value=--dry-run` | Prevents misinterpretation as another option |
| Value with hyphen and spaces | `--value="-draft mode"` | Quotes keep the value as a single token |
| Positional argument is a negative number | Check parser; consider switching to a named option | Negative token may collide with short-option syntax |

A helpful rule of thumb: when a value starts with `-`, attach it directly to the option with `=`. When a value contains spaces, wrap the entire value in quotes. If the value is a positional argument, explicitly verify how the parser recognizes negative tokens.

## 8. Troubleshooting when a command receives the wrong value

When a command receives an incorrect value or reports an unexpected error, check in order:

1. **Check the hyphen character.** Use the ASCII hyphen `-` (U+002D). Do not substitute the mathematical minus sign `−` or en dash `–`.
2. **Check the boundary between option and value.** Try `--option=-12` or `--option=--dry-run`.
3. **Check spaces.** If the value contains spaces, enclose the entire value in quotes.
4. **Check parameter type.** `"-12"` must be converted to an appropriate numeric type; `"--dry-run"` can only remain intact if the parameter is `String` or has a matching converter.
5. **Check validation.** A value may parse cleanly yet still violate constraints like `@Positive`, `@Min`, or business rules.
6. **Check version.** Cross-check against the syntax and parser of the exact Spring Shell version your application uses.
7. **Check execution mode.** When running commands via scripts or an OS terminal, the outer shell may also process quotes and escapes. Distinguish outer-shell errors from Spring Shell errors.

If the default syntax does not satisfy your required CLI contract, Spring Shell 4 provides the `CommandParser` extension point. The application can implement a custom parser and register it as a bean in the ApplicationContext to control how options and arguments are distinguished. Only do this after clearly specifying the rules you need to change and writing tests for both valid and invalid inputs.

## 9. Checklist for designing commands with hyphen-prefixed values

- [ ] Negative values are passed via named options when possible.
- [ ] Option and value are joined with an equals sign when the value starts with `-`.
- [ ] Strings like `--dry-run` are preserved when the command expects `String`.
- [ ] Values containing spaces are enclosed in quotes.
- [ ] ASCII hyphens are used, avoiding alternative dash characters.
- [ ] Java types match the passed values.
- [ ] Validation accurately reflects business rules for negative numbers.
- [ ] Positional arguments starting with hyphens have been tested against the actual parser.
- [ ] Scripts and external terminal invocations have been tested separately.
- [ ] A custom parser is added only when default syntax does not meet requirements.

## 10. References

- [Spring Shell — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): parsing rules for long options, short options, arguments, and replacing DefaultCommandParser.
- [Spring Shell — DefaultCommandParser API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/DefaultCommandParser.html): default syntax and the `parse(String)` method.
- [Spring Shell — CommandParser API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandParser.html): extension point for applications to define custom command parsing.
- [Spring Shell — Option annotation API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html): declaring short name, long name, required flag, and default value.

When passing negative numbers or strings starting with a hyphen, make the boundary between option and data explicit. The `--option=value` syntax is the clearest and least ambiguous choice for these cases; quotes are added when the value contains spaces. For positional arguments starting with a hyphen, verify parser behavior or switch to a named option to make the CLI contract clearer.
