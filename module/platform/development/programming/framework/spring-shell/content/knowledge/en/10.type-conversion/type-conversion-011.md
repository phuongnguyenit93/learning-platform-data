# Conversion Error Messages with Option Names and Valid Examples

When a user enters an invalid value for an option, the error message should help them fix the command line immediately. A helpful message should clearly state the option name, the expected value or format, and at least one valid example. For instance, instead of merely saying "cannot convert string to date", the CLI should state explicitly that `--from` must follow the `yyyy-MM-dd` format, e.g., `2026-11-26`.

Spring Shell 4.x combines Spring Framework's type conversion mechanism with Bean Validation. Bean Validation can automatically display the option name alongside the constraint message. For conversion errors occurring before the command method is called, design the input layer appropriately to preserve the option context. This lesson covers classifying errors, crafting actionable messages, and testing error content.

## 1. What Makes a Good Conversion Error Message?

Consider a user invoking:

~~~text
report --from=26/11/2026 --limit=abc
~~~

A generic error like `Conversion failed` does not tell the user which part needs to be fixed. A good message should include these elements:

| Element | Purpose | Example |
|---|---|---|
| Option name | Pinpoint what needs fixing | `--from` |
| Expected value or data type | State the accepted format clearly | Date in `yyyy-MM-dd` |
| Valid example | Give the user a template to copy | `--from=2026-11-26` |
| Valid range | State bounds when applicable | `--limit` is an integer from 1 to 500 |
| Next action | Guide how to fix it | Change the value and re-run the command |

Example messages:

~~~text
--from: must follow the format yyyy-MM-dd (example: 2026-11-26).
--limit: must be an integer from 1 to 500 (example: 25).
~~~

Keep messages short, tied to the specific option, and avoid showing stack traces for routine input errors.

## 2. Identifying Which Stage the Error Occurs In

A command line goes through several stages. Where the error occurs determines how the option name and valid example are attached:

~~~mermaid
flowchart TD
    A[User enters command] --> B[CommandParser parses syntax]
    B --> C[Convert String to Java type]
    C --> D[Bean Validation]
    D --> E[Command method]
    E --> F[Check business rules]
    F --> G[Service and result]
~~~

| Stage | Error Example | How to Produce the Message |
|---|---|---|
| Parsing | Missing value after `--limit` or invalid option syntax | Fix command syntax and help text |
| Type conversion | `abc` cannot convert to `Integer` | Keep input as `String` to validate format before parsing, or use a converter with a clear message |
| Bean Validation | String does not match date pattern | Set `message` on the constraint; Spring Shell attaches the option name automatically |
| Business check | Syntactically valid date not allowed in the report | Throw an error naming the option, rule, and example |
| Execution | Service cannot access data | Handle as a business or system error; do not mislabel as a conversion error |

Key point: when a parameter is declared as `Integer`, `LocalDate`, or a custom domain type, Spring must convert the input string before invoking the command method. If conversion fails, neither the method body nor parameter constraints have a chance to run. Consequently, `@Min` can check an already-converted integer, yet cannot nicely describe the case where a user enters `abc` for an `Integer` parameter.

## 3. Using Bean Validation to Automatically Attach Option Names to Messages

Spring Shell integrates Bean Validation. Constraints placed on command parameters are checked before method execution. When violated, Spring Shell displays the option name alongside the constraint message. The official documentation illustrates output like:

~~~text
The following constraints were not met:
    --password: size must be between 8 and 40
Error while executing command change-password: USAGE_ERROR
~~~

To write custom guidance, set the `message` attribute on the constraint. For text inputs such as dates or integers, you can accept the value as `String`, check its shape with `@Pattern`, and convert to the Java type once the input passes shape validation.

Example:

~~~java
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import jakarta.validation.constraints.Pattern;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ReportCommands {

    @Command(
            name = "report",
            description = "Generate report by date",
            help = "Usage: report --from=<yyyy-MM-dd> [--limit=<number>]"
    )
    public String report(
            @Option(
                    longName = "from",
                    required = true,
                    description = "Start date in yyyy-MM-dd"
            )
            @Pattern(
                    regexp = "\\d{4}-\\d{2}-\\d{2}",
                    message = "must follow the format yyyy-MM-dd (example: 2026-11-26)"
            )
            String fromText,

            @Option(
                    longName = "limit",
                    defaultValue = "20",
                    description = "Record count from 1 to 500"
            )
            @Pattern(
                    regexp = "\\d+",
                    message = "must be a positive integer from 1 to 500 (example: 25)"
            )
            String limitText) {

        LocalDate from;
        try {
            from = LocalDate.parse(fromText);
        } catch (DateTimeParseException exception) {
            throw new IllegalArgumentException(
                    "Option --from must be a valid calendar date in the format "
                    + "yyyy-MM-dd (example: --from=2026-11-26).",
                    exception
            );
        }

        int limit;
        try {
            limit = Integer.parseInt(limitText);
        } catch (NumberFormatException exception) {
            throw new IllegalArgumentException(
                    "Option --limit must be an integer from 1 to 500 "
                    + "(example: --limit=25).",
                    exception
            );
        }

        if (limit < 1 || limit > 500) {
            throw new IllegalArgumentException(
                    "Option --limit must be between 1 and 500 "
                    + "(example: --limit=25)."
            );
        }

        return "Generating report from " + from + ", limit " + limit + " records.";
    }
}
~~~

In your application, add the corresponding Bean Validation implementation, such as the `spring-boot-starter-validation` dependency when using Spring Boot.

When a user enters `--limit=abc`, the constraint on the `String` parameter can run and produce an error tied to `--limit`. If they enter `--limit=900`, the string still matches a numeric shape; the range check inside the method produces a message specific to the 1 to 500 bound.

`@Pattern` only validates string shape. The regex `\\d{4}-\\d{2}-\\d{2}` still allows strings like `2026-19-45`. You must convert via `LocalDate.parse()` to verify an actual calendar date.

## 4. Distinguishing Format Errors from Value Errors

A value may match the expected format yet still violate range or business rules:

| Option | Valid Shape | Valid Value | Error Example |
|---|---|---|---|
| `--from` | `yyyy-MM-dd` | Real calendar date | `2026-19-45` |
| `--limit` | Digits only | Integer from 1 to 500 | `900` |
| `--format` | Text string | `csv` or `json` | `xml` |
| `--port` | Digits only | Integer from 1 to 65535 | `70000` |

Split validation into two steps:

1. Check syntax or shape using Bean Validation.
2. Convert to the Java type and check value ranges using code or appropriate constraints.

Example for dates:

~~~java
LocalDate parseFromDate(String rawValue) {
    try {
        return LocalDate.parse(rawValue);
    } catch (DateTimeParseException exception) {
        throw new IllegalArgumentException(
                "Option --from must be a valid calendar date in the format "
                + "yyyy-MM-dd (example: --from=2026-11-26).",
                exception
        );
    }
}
~~~

Example for numbers:

~~~java
int parseLimit(String rawValue) {
    final int limit;
    try {
        limit = Integer.parseInt(rawValue);
    } catch (NumberFormatException exception) {
        throw new IllegalArgumentException(
                "Option --limit must be an integer from 1 to 500 "
                + "(example: --limit=25).",
                exception
        );
    }

    if (limit < 1 || limit > 500) {
        throw new IllegalArgumentException(
                "Option --limit must be between 1 and 500 "
                + "(example: --limit=25)."
        );
    }
    return limit;
}
~~~

The methods above embed the option name in the message text. You can reuse this pattern when multiple commands share the same rule, or extract specialized helpers per data type.

## 5. When Should You Accept String Instead of the Target Type?

Choose parameter types based on the desired error experience:

| Declaration | Pros | Cons |
|---|---|---|
| `@Option Integer limit` | Command code receives the converted number | Non-numeric strings fail before entering the method |
| `@Option String limit` + `@Pattern` + parse | Can attach format errors with option name and example | Must convert type and check range manually |
| `@Option LocalDate from` | Method receives the date directly | Date parse errors may lack domain guidance |
| `@Option String from` + `LocalDate.parse` | Full control over format and concrete examples | Must handle conversion and invalid-date errors manually |

When you need error messages tailored to the exact option name, keeping the input as `String` is easy to control. Once validated, convert it to the Java type before calling the service.

Spring Framework's `ConversionFailedException` carries source type, target type, and offending value. It has no dedicated property for the Spring Shell option name. Therefore, if the UI must display `--limit` or `--from` alongside a valid example, add that context at the command/validation layer.

When a type is simple and default conversion errors are clear enough, declaring the target type directly remains fine:

~~~java
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "count")
public String count(
        @Option(longName = "limit", defaultValue = "20")
        @Min(value = 1, message = "must be greater than or equal to 1")
        @Max(value = 500, message = "must not exceed 500")
        Integer limit) {
    return "Limit: " + limit;
}
~~~

In this example, `@Min` and `@Max` check the already-converted `Integer` value. If the user enters `--limit=abc`, a conversion error occurs prior to validation. When product requirements mandate showing a valid example even for non-numeric input, use `String` combined with `@Pattern` and manual parsing.

## 6. Custom Converters and Limits on Option Context

Spring Framework provides `Converter<S, T>` to convert from a source type to a target type. A converter receives the source value via `convert(S source)` and can throw `IllegalArgumentException` when the data is invalid.

Example converter for a report format type:

~~~java
import java.util.Locale;
import org.springframework.core.convert.converter.Converter;
import org.springframework.stereotype.Component;

enum ReportFormat {
    CSV, JSON
}

@Component
class StringToReportFormatConverter
        implements Converter<String, ReportFormat> {

    @Override
    public ReportFormat convert(String source) {
        try {
            return ReportFormat.valueOf(
                    source.trim().toUpperCase(Locale.ROOT));
        } catch (IllegalArgumentException exception) {
            throw new IllegalArgumentException(
                    "Invalid report format; supported values are "
                    + "csv or json (example: --format=csv).",
                    exception
            );
        }
    }
}
~~~

Converters are well suited for centralizing conversion rules for domain types reused in many places. However, the `Converter<String, ReportFormat>` signature receives only the source string, not option names like `--format`. Consequently, a shared converter cannot easily include the exact option name across every command. Put valid-value examples in the domain type's message; use Bean Validation or command-level parsing when you need the exact option name attached.

When using converters in a Spring Shell 4.x application, register the converter as a Spring bean and use a Spring Shell version that supports the active command model. Version 4.0.3 fixed the bug where custom converters failed to work with annotation-declared commands.

## 7. Using ExitStatusExceptionMapper for Command-Thrown Errors

Once a command has begun executing and detects an invalid value itself, you can use `ExitStatusExceptionMapper` to map the exception to an exit status and friendly message. Spring Shell supports attaching a mapper by bean name in `@Command`.

Example:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
class ShellErrorConfiguration {

    @Bean
    ExitStatusExceptionMapper usageErrorMapper() {
        return exception -> {
            if (exception instanceof IllegalArgumentException) {
                String message = exception.getMessage() == null
                        ? "Invalid input value."
                        : exception.getMessage();
                return new ExitStatus(
                        ExitStatus.USAGE_ERROR.code(), message);
            }
            return ExitStatus.EXECUTION_ERROR;
        };
    }
}
~~~

Attach the mapper to the command:

~~~java
@Command(
        name = "report",
        exitStatusExceptionMapper = "usageErrorMapper"
)
public String report(
        @Option(longName = "from", required = true) String fromText) {

    LocalDate from = parseFromDate(fromText);
    return "Report from " + from;
}
~~~

`ExitStatusExceptionMapper` handles exceptions thrown during command execution. Do not use it to replace Bean Validation for constraint errors, or assume it catches every parsing and conversion error occurring before the command method runs. For input errors at the validation stage, put messages directly on constraints so Spring Shell attaches the option name.

Command exit status also differs from the JVM process exit code. The mapper controls the command's `ExitStatus`; exiting the process with an appropriate code is handled by separate application configuration.

## 8. Writing Validation Messages with Valid Examples

Rules for writing error messages:

- Name the exact option with its `--` or `-` prefix.
- State the required data type or format clearly.
- Write the example using valid Spring Shell syntax.
- State the valid range if the value is bounded.
- Never include stack traces or Java class names in user-facing messages.
- Never print tokens, passwords, or sensitive data in error messages.

Sample messages:

| Option | Recommended Message |
|---|---|
| `--from` | `must follow the format yyyy-MM-dd (example: --from=2026-11-26)` |
| `--limit` | `must be an integer from 1 to 500 (example: --limit=25)` |
| `--format` | `accepts only csv or json (example: --format=csv)` |
| `--port` | `must be an integer from 1 to 65535 (example: --port=8080)` |
| `--output` | `must be a valid file path (example: --output=reports/result.csv)` |

When a message comes from Bean Validation, there is no need to repeat the option name in the `message` attribute because Spring Shell already prepends the option name when rendering. You can write only the description after the colon, e.g., `must be an integer from 1 to 500 (example: 25)`.

## 9. Testing Error Message Content

Command tests should verify that error messages contain both the option name and a valid example. Example using `ShellTestClient`:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = {
        ReportCommands.class,
        ShellErrorConfiguration.class
})
class ReportCommandsTests {

    @Autowired
    ShellTestClient client;

    @Test
    void reportsTheOptionNameAndValidDateExample() throws Exception {
        ShellScreen screen = client.sendCommand(
                "report --from=26/11/2026");

        ShellAssertions.assertThat(screen)
                .containsText("--from")
                .containsText("yyyy-MM-dd")
                .containsText("2026-11-26");
    }

    @Test
    void reportsTheOptionNameAndValidLimitExample() throws Exception {
        ShellScreen screen = client.sendCommand(
                "report --from=2026-11-26 --limit=abc");

        ShellAssertions.assertThat(screen)
                .containsText("--limit")
                .containsText("1 to 500")
                .containsText("25");
    }
}
~~~

Include dedicated test cases for:

1. Invalid string shape, e.g., date `26/11/2026`.
2. Valid shape yet invalid value, e.g., date `2026-19-45`.
3. Invalid numeric type, e.g., `--limit=abc`.
4. Valid type yet out of range, e.g., `--limit=900`.
5. Missing required option.
6. Valid values, to ensure error messages do not appear erroneously.

Do not merely assert that the screen contains the word "error". Verify the exact option, format or range, and example the user can re-enter.

## 10. Common Mistakes

| Symptom | Cause | How to Fix |
|---|---|---|
| Error only says `Failed to convert` | Using target-typed parameters and relying solely on default conversion errors | Accept `String`, validate with `@Pattern`, then parse |
| `@Min` fails to report `abc` as desired | Numeric conversion fails before validation runs | Validate string shape before converting to a number |
| Message lacks the option name | Error thrown from a shared helper or converter | Attach errors to parameters via Bean Validation or add the option name in command-level messages |
| Regex accepts non-existent dates | Regex only checks shape, not calendar validity | Call `LocalDate.parse()` and catch `DateTimeParseException` |
| Users do not know valid values | Message only says "invalid value" | Add format, bounds, and an example |
| Mapper does not handle validation errors | Mapper applies to exceptions during command execution | Use Bean Validation `message` for constraint errors |
| Stack trace clutters the terminal | Printing technical exceptions for input errors | Return a concise message and keep the cause in internal logs if needed |

## 11. Hands-On Exercise

Create a `user search` command with two options:

- `--created-after`: date in `yyyy-MM-dd` format, required.
- `--limit`: integer from 1 to 100, default `20`.

Requirements:

1. If the date is malformed, display `--created-after`, the expected format, and example `2026-11-26`.
2. If the date has valid shape yet does not exist, display an invalid calendar date message and a valid example.
3. If `--limit` is not an integer, display the option name and example `--limit=25`.
4. If `--limit` is outside 1 to 100, display the bounds along with an example.
5. Write `ShellTestClient` tests for at least one format error, one range error, and one success case.

Try these commands:

~~~text
user search --created-after=26/11/2026
user search --created-after=2026-19-45
user search --created-after=2026-11-26 --limit=abc
user search --created-after=2026-11-26 --limit=500
user search --created-after=2026-11-26 --limit=25
~~~

## References

- [Spring Shell – Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Spring Shell – Exception Handling](https://docs.spring.io/spring-shell/reference/commands/exception-handling.html)
- [Spring Shell 4.0.3 Release Notes – Custom converter fix](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.3)
- [Spring Shell API – @Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
- [Spring Shell API – ExitStatusExceptionMapper](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/exit/ExitStatusExceptionMapper.html)
- [Spring Framework – Type Conversion](https://docs.spring.io/spring-framework/reference/core/validation/convert.html)
- [Spring Framework API – ConversionFailedException](https://docs.spring.io/spring-framework/docs/current/javadoc-api/org/springframework/core/convert/ConversionFailedException.html)
- [Spring Shell 4.0.4 Release Notes](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.4)
