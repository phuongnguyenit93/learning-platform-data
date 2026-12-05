# Arity of Multi-Valued Options in Spring Shell 3.x

An option normally accepts a single value, such as `--output report.csv`. However, some commands need an option that accepts multiple values sharing the same role: multiple tags, multiple file paths, multiple environment codes, or a sequence of numbers. Spring Shell 3.x uses the concept of **arity** to define the minimum and maximum number of tokens the parser must collect for an option.

For example, a deployment command might accept from one to three tags:

```text
deploy --tag stable
deploy --tag stable candidate
deploy --tag stable candidate production
```

If the user passes no value after `--tag`, or passes four values when the limit is three, the parser can report an error before invoking the command. This lesson explains how to declare arity in Spring Shell 3.x using programmatic registration, the new annotation model, and the legacy annotation model.

## 1. What Is Arity?

Arity is the number of tokens the parser collects for an option. It defines the allowed range of value counts following the option name. Arity does not replace the Java parameter type: types like `String[]` or collections hold the values after the parser collects them, while arity governs how many values the parser is permitted to collect.

Distinguishing three concepts:

| Concept | Question answered | Example |
| --- | --- | --- |
| Parameter type | In what form is the data received? | `String[]`, `List<String>`, `int[]` |
| Arity | How many tokens does the option accept? | From 1 to 3 values |
| Required | Must the user pass the option? | `--tag` must be present in the command |

For example, `String[] tags` indicates the method accepts a string array. `arity(1, 3)` restricts the option to between one and three tokens. `required()` requires the user to include that option on the command line. These three settings complement one another.

## 2. Built-in Arity Levels

Spring Shell 3.x provides the `CommandRegistration.OptionArity` enum with common presets:

| Value | Min tokens | Max tokens | Meaning |
| --- | ---: | ---: | --- |
| `ZERO` | 0 | 0 | Option accepts no value |
| `ZERO_OR_ONE` | 0 | 1 | Optionally accepts no value or one value |
| `EXACTLY_ONE` | 1 | 1 | Accepts exactly one value |
| `ZERO_OR_MORE` | 0 | Unlimited | Accepts an empty list or multiple values |
| `ONE_OR_MORE` | 1 | Unlimited | Accepts at least one value |
| `NONE` | Unset | Unset | Arity not explicitly set; uses the resolver's default rule |

`ZERO`, `ZERO_OR_ONE`, `EXACTLY_ONE`, `ZERO_OR_MORE`, and `ONE_OR_MORE` represent count ranges. `NONE` is a technical marker indicating arity has not been set, not an option kind users enter.

When a specific range such as two to four values is needed, use min/max instead of the enum:

```java
.arity(2, 4)
```

## 3. Declaring Arity via Programmatic Registration

With `CommandRegistration`, use `withOption()` to declare the option, data type, requirement, and arity. The following example creates a `deploy` command accepting one to three tags:

```java
import java.util.Arrays;
import org.springframework.context.annotation.Bean;
import org.springframework.shell.command.CommandRegistration;

@Bean
CommandRegistration deployCommand() {
    return CommandRegistration.builder()
            .command("deploy")
            .withOption()
                .longNames("tag")
                .type(String[].class)
                .required()
                .arity(1, 3)
                .and()
            .withTarget()
                .function(context -> {
                    String[] tags = context.getOptionValue("tag");
                    return "Deployment tags: " + Arrays.toString(tags);
                })
                .and()
            .build();
}
```

Valid invocations:

```text
deploy --tag stable
deploy --tag stable candidate
deploy --tag stable candidate production
```

Invalid cases:

```text
deploy
deploy --tag
deploy --tag stable candidate production emergency
```

Because the option is marked `required()`, invoking `deploy` without `--tag` reports a missing required option. Once `--tag` is passed, the parser checks the token count: fewer than one value or more than three values violates arity. If the option is not required, you can omit `.required()` or use `.required(false)`; when the option appears, the token limit is still enforced.

`type(String[].class)` is critical in this example: it tells the target to expect a string array. If the option accepts integers, use the corresponding array type such as `int[].class` and verify conversion of each token.

## 4. Declaring with the New Annotation Model in Spring Shell 3.x

Spring Shell 3.x has a new annotation model using `@Command` and `@Option`. In this model, you can declare `arity` with the `OptionArity` enum, or declare `arityMin` and `arityMax` separately.

Example option accepting one to three tags:

```java
import java.util.Arrays;
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class DeployCommands {

    @Command(command = "deploy")
    public String deploy(
            @Option(
                    longNames = "tag",
                    required = true,
                    arityMin = 1,
                    arityMax = 3)
            String[] tags) {

        return "Deployment tags: " + Arrays.toString(tags);
    }
}
```

You can use the enum when the arity range matches a built-in preset:

```java
import java.util.Arrays;
import org.springframework.shell.command.CommandRegistration;

@Command(command = "deploy")
public String deploy(
        @Option(
                longNames = "tag",
                required = true,
                arity = CommandRegistration.OptionArity.ONE_OR_MORE)
        String[] tags) {
    return Arrays.toString(tags);
}
```

`ONE_OR_MORE` allows one or more values; `ZERO_OR_MORE` allows zero or more values. If an upper bound is needed, such as at most three values, use `arityMin` and `arityMax`.

Precedence rules for min/max attributes:

- If `arityMin` has a non-negative value, it is used instead of `arity`. If `arityMax` is not set, max defaults to min.
- If only `arityMax` is set with a non-negative value, min defaults to `0`.
- If both min and max are set, the parser uses that exact range.

For example, `arityMin = 2` without setting `arityMax` is equivalent to accepting exactly two tokens. `arityMax = 3` without setting min is equivalent to zero to three tokens. For readability and to avoid ambiguous configuration, pick one style: either the enum or the min/max pair.

## 5. Limitations of Legacy Annotation `@ShellOption`

Spring Shell 3.x still supports the legacy annotation model with `@ShellComponent`, `@ShellMethod`, and `@ShellOption`. In this model, `@ShellOption(arity = n)` only lets you declare a maximum limit; you cannot specify a separate minimum count.

Example accepting at most three tags:

```java
import java.util.Arrays;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class LegacyDeployCommands {

    @ShellMethod(key = "deploy")
    public String deploy(
            @ShellOption(value = "--tag", arity = 3) String[] tags) {
        return "Deployment tags: " + Arrays.toString(tags);
    }
}
```

In the legacy model, `arity = 3` cannot express "at least one and at most three". If business rules require at least one element, add validation inside the method or service. When min/max constraints are needed directly at the parser level, prefer programmatic registration or Spring Shell 3.x's new annotation model.

Do not confuse the two identically named `arity` attributes across the two annotation models: the new annotation takes the `OptionArity` enum and adds `arityMin`/`arityMax`; legacy `@ShellOption` takes a single integer.

## 6. How Users Pass Multiple Values

For an option with arity greater than one, users place consecutive tokens after the option name. There is no need to repeat the option name for each value.

```text
deploy --tag stable candidate production
```

The parser collects all three values into the same `tags` parameter. The following invocation is not how multiple values of a single arity-based option occurrence are passed:

```text
deploy --tag stable --tag candidate --tag production
```

Pass the values contiguously after a single `--tag` declaration, matching the defined arity.

If a value contains spaces, wrap that individual value in single or double quotes:

```text
deploy --tag stable "release candidate" production
```

The parser treats `release candidate` as a single token. The outer quotes do not become part of the parsed value. This is helpful when an option accepts environment names, paths, or labels containing spaces.

If the command has other options, they can be placed after the value group:

```text
deploy --tag stable candidate --region ap-southeast-1
```

Check the actual command syntax and generated help to confirm the parser properly separates the value group from subsequent options. Avoid placing an unbounded-arity option before other parameters if the parser has no clear boundary to know where the value group ends.

## 7. Arity Differs from Required, Default Value, and Validation

Arity checks the number of tokens bound to an option. Other rules still play distinct roles:

| Configuration | Effect | Example |
| --- | --- | --- |
| `required()` / `required = true` | Requires the option to appear | `--tag` must be present |
| `arity(1, 3)` / `arityMin`, `arityMax` | Limits the token count when the option is passed | From one to three tags |
| `defaultValue` | Provides a value when the user omits the option per configuration | Default `--format json` |
| Bean Validation / business checks | Validates the content of each value | Each tag is non-empty and has no forbidden characters |

A list with exactly three elements can still be invalid in business terms—for instance, containing duplicate tags or nonexistent environment names. Arity does not check those conditions. After the parser binds data, use validation or a service to inspect each element's content.

Do not use a default value to mask a required multi-value option. For important lists, declare `required` and `arity` explicitly; if a sensible default exists, explain in help how that default applies.

## 8. Arity of Boolean Options

In Spring Shell 3.x, `boolean` and `Boolean` types are typically treated as flags with a default arity of `0`: the presence of the option sets the value to `true`. When omitted, primitive `boolean` defaults to `false`; wrapper `Boolean` can be `null` if no default value is declared.

Example:

```java
@ShellMethod("Stop the system")
public String shutdown(boolean force) {
    return "force=" + force;
}
```

Users can invoke `shutdown --force` to turn on the flag. If you want a boolean to accept an explicit value such as `--force true`, set `@ShellOption(arity = 1, defaultValue = "false")` in the legacy model or declare the appropriate arity in the new model. This is a special case for booleans; do not infer that all multi-value options are valueless flags.

## 9. What Happens When Arity Does Not Match?

Spring Shell checks token counts while parsing options. When the count is below min, the parser throws `NotEnoughArgumentsOptionException`. When the count exceeds max, the parser throws `TooManyArgumentsOptionException`.

For a `--tag` option with arity from one to two:

| Command | Result |
| --- | --- |
| `deploy --tag` | Error: requires at least one value |
| `deploy --tag stable` | Valid, receives one element |
| `deploy --tag stable candidate` | Valid, receives two elements |
| `deploy --tag stable candidate production` | Error: exceeds two values |

These errors occur before target logic processes the list. Keep error messages brief and indicate clearly which option is short of or over the limit. If custom formatting is needed, configure exception handling appropriate to the application's command registration.

## 10. Testing Arity

Unit tests that call the Java method directly only test array or collection processing logic. They do not verify whether the parser collects the right number of tokens. Integration tests running the command via Spring Shell 3.x test support are required.

For an option with arity from one to three, test at least these cases:

| Case | What to verify |
| --- | --- |
| Option absent | Reports missing option if required |
| Option present with no values | Insufficient token count error |
| One value | Array contains one correct element |
| Two values | Array preserves order of two elements |
| Three values | Array preserves order of three elements |
| Four values | Exceeds maximum arity error |
| Value with spaces | Quotes keep value as one token |
| Wrong-typed value | Conversion error occurs before calling target |
| Invalid content | Validation/service rejects despite valid count |

If using programmatic registration, test `.arity(min, max)` and `.type(...)` settings. If using the annotation model, test `arityMin`/`arityMax` or the `OptionArity` enum. If still using legacy `@ShellOption`, test the max limit and separately test the min condition in application logic.

## 11. Common Mistakes

| Symptom | Cause | Solution |
| --- | --- | --- |
| Only receives one value despite arity > 1 | Target parameter is a scalar type like `String` instead of array/collection | Use `String[]`, `List<String>`, or an appropriate collection type |
| Missing values yet command still runs | Min was not declared or using legacy annotation | Use `arityMin` or `.arity(min, max)`; legacy requires additional validation |
| Option treated as missing despite positional value entered | Position not configured on option in programmatic registration | Declare `.position(...)` if intending to map positional tokens to the option |
| Value after option assigned to wrong option | Arity lacks proper bound or ambiguous syntax | Set an explicit max and arrange options clearly for parsing |
| List contains wrong-typed element | Token cannot convert to the element type | Check conversion and report expected type |
| Repeating option name does not merge list | Parser handles each option occurrence according to arity | Place multiple tokens after a single option occurrence |
| Boolean option expects a value | Forced arity to 1 | Choose flag arity 0 or value arity 1 explicitly as intended |

## 12. Comprehensive Practice Exercise

Build a `deploy` command that accepts a list of deployment tags and several options:

1. Create a `--tag` option of type `String[]`, required, accepting one to three values.
2. Create a `--region` option accepting exactly one value.
3. Create a `--dry-run` option as a boolean flag.
4. Validate that tag names are non-empty, non-duplicate, and contain only valid characters.
5. Try entering one, two, and three tags; then try entering zero tags and four tags.
6. Try a tag containing spaces and confirm quoting works properly.
7. Write integration tests for the parser and unit tests for list validation.
8. Write an additional version using legacy `@ShellOption` to observe the limitation of not being able to declare min arity; add validation inside the method.

Once finished, you should be able to explain how arity controls token counts, why parameter types must be arrays or collections, how `required` differs from min arity, and when to choose the new annotation model over the legacy model.

## 13. Completion Criteria

| Competency | Criterion |
| --- | --- |
| Concepts | Distinguish arity, data type, and required |
| Enum | Properly select `ZERO`, `ZERO_OR_ONE`, `EXACTLY_ONE`, `ZERO_OR_MORE`, `ONE_OR_MORE` |
| Min/max | Able to declare a specific count range |
| Programmatic | Configure `.type(...)`, `.required()`, and `.arity(min, max)` |
| Annotation model | Use `@Option(arity=...)` or `arityMin`/`arityMax` |
| Legacy model | Understand `@ShellOption(arity=...)` sets max only and add validation |
| Parser | Properly handle multiple tokens, quoting, and out-of-bounds errors |
| Testing | Have tests for below min, in range, above max, and wrong-typed data |

## References

- [Spring Shell 3.4 — Arity](https://docs.spring.io/spring-shell/reference/3.4/options/arity.html)
- [Spring Shell 3.4 — `@Option` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Option.html)
- [Spring Shell 3.3 — `CommandRegistration.OptionArity` API](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/command/CommandRegistration.OptionArity.html)
- [Spring Shell 3.4 — Positional Options](https://docs.spring.io/spring-shell/reference/3.4/options/positional.html)
