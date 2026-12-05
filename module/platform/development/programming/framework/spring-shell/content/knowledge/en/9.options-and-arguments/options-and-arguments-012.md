# Handling Repeated Options According to Parser Rules

In many command-line tools, users can repeat the same option to pass multiple values, such as `--tag java --tag spring`. However, not every parser accumulates multiple occurrences of the same key. In Spring Shell, you must distinguish **repeating a key** from **a single key accepting multiple values via arity**. These two forms look similar on the surface, but they are two different syntactic contracts.

In Spring Shell 3.x's command model, the way to declare an option accepting multiple values is to use an array or collection type combined with an appropriate arity. The parser reads one occurrence of the option and collects the permitted number of values. Legacy Spring Shell documentation also warns that keys should not be repeated in named parameter invocations. Therefore, your application should clearly document the supported syntax and test it against the actual parser.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish repeating a key from passing multiple values for a single option occurrence.
- Explain the role of arity when the parser collects values.
- Declare multi-valued options with `@Option`, arrays, or collections in Spring Shell 3.x.
- Choose `ZERO_OR_MORE`, `ONE_OR_MORE`, or min/max bounds according to command requirements.
- Understand why `--tag a --tag b` does not automatically form a list.
- Distinguish option aliases from multiple occurrences of the same option.
- Write tests confirming that the parser handles exact value counts, missing-value errors, and out-of-bounds errors.

## 1. Two Different Meanings of Passing Multiple Values

Suppose an `artifact publish` command accepts multiple tags to attach to an artifact. Users might think of two ways to write it:

**Repeating the key for each value:**

```text
artifact publish --tag stable --tag preview --tag latest
```

**One key taking multiple values:**

```text
artifact publish --tag stable preview latest
```

The two lines do not automatically have the same meaning. The first line contains three occurrences of the `tag` key. The second line contains one occurrence of the `tag` key, followed by three values. The parser needs explicit rules to decide which values belong to the option and when to stop collecting.

In Spring Shell 3.x, arity defines how many values the parser accepts for an option. When the parameter is an array or collection, collected values can be converted into a data structure. This is the proper mechanism for representing a multi-valued option.

Do not assume that the parser automatically accumulates multiple occurrences of a key like some other CLI frameworks. Legacy Spring Shell documentation explicitly states that keys should not be repeated when passing named parameters; for example, `--numbers 1 --numbers 2 --numbers 3` is noted as not working. For the version and command model in use, follow the documented contract and verify it with tests.

## 2. Arity Is Value Count, Not Key Repetition Count

Arity answers the question: **once the parser encounters an option, how many values does that option take?** It does not mean how many times the key is allowed to appear.

For example, for the `--tag` option:

| Arity setting | Number of values in one occurrence |
|---|---:|
| `ZERO` | 0 |
| `ZERO_OR_ONE` | 0 or 1 |
| `EXACTLY_ONE` | Exactly 1 |
| `ZERO_OR_MORE` | 0 or more |
| `ONE_OR_MORE` | At least 1 |

If an option needs one or more tags, `ONE_OR_MORE` expresses that requirement accurately. If an option may take zero or many tags, `ZERO_OR_MORE` can fit. If exactly two values are needed, set `arityMin = 2` and `arityMax = 2` in the new annotation model or use `.arity(2, 2)` in the programmatic model.

Example syntax of a single occurrence with multiple values:

```text
artifact publish --tag stable preview latest
```

With arity `ONE_OR_MORE`, the parser collects the option's values according to command parsing rules until it reaches a limit or encounters a token boundary recognized as the next command component. If there are additional options, write them clearly and test combined ordering.

## 3. Declaring Multi-Valued Options with Annotations in Spring Shell 3.x

In the new annotation model, `@Option` can declare arity. When the parameter is an array or collection, Spring Shell converts the parsed values into the corresponding structure.

Example command accepting one or more tags:

```java
import org.springframework.shell.command.CommandRegistration.OptionArity;
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
public class ArtifactCommands {

    @Command(command = "artifact publish")
    public String publish(
            @Option(
                    longNames = "tag",
                    arity = OptionArity.ONE_OR_MORE) String[] tags) {
        return "Tags: " + String.join(", ", tags);
    }
}
```

Users can invoke:

```text
shell:> artifact publish --tag stable preview latest
Tags: stable, preview, latest
```

`String[]` receives the values collected by the parser. `OptionArity.ONE_OR_MORE` requires at least one value and allows multiple values. This is one occurrence of `--tag` with multiple values governed by arity.

You can use `List<String>` or an appropriate collection type if the generic type is converted properly by Spring in your project's version. Arrays are usually simpler to read and test when starting out.

## 4. Limiting the Number of Values

Not every multi-valued option should accept an unbounded number of values. For example, a comparison command needs at least two labels and at most three labels. In that case, set explicit bounds.

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;

@Command(command = "environment compare")
public String compare(
        @Option(
                longNames = "target",
                arityMin = 2,
                arityMax = 3) String[] targets) {
    return "Comparing: " + String.join(" vs ", targets);
}
```

Valid invocations under this contract:

```text
environment compare --target dev staging
environment compare --target dev staging production
```

Missing-value case:

```text
environment compare --target dev
```

Out-of-bounds case:

```text
environment compare --target dev staging production qa
```

The parser can report missing or excess value errors before the command method is called. That is the benefit of declaring arity: bounds are enforced at the input parsing layer instead of passing an unexpectedly sized array to the command.

## 5. Declaring with `CommandRegistration`

If a command is built programmatically, arity is set on `OptionSpec`. This is useful when commands are registered from beans or constructed dynamically from configuration.

```java
import org.springframework.shell.command.CommandRegistration;
import org.springframework.shell.command.CommandRegistration.OptionArity;

CommandRegistration registration = CommandRegistration.builder()
        .command("artifact publish")
        .withOption()
            .longNames("tag")
            .type(String[].class)
            .arity(OptionArity.ONE_OR_MORE)
            .and()
        .withTarget()
            .function(context -> {
                String[] tags = context.getOptionValue("tag");
                return "Tags: " + String.join(", ", tags);
            })
            .and()
        .build();
```

Here, `.type(String[].class)` describes the option's data type; `.arity(OptionArity.ONE_OR_MORE)` describes how many values the parser collects. These two settings complement each other: the data type specifies the shape of the result, while arity tells the parser how many values to capture.

You can limit using min/max:

```java
.withOption()
    .longNames("target")
    .type(String[].class)
    .arity(2, 3)
    .and()
```

The programmatic declaration expresses min/max directly. With the new annotation model, use `arityMin` and `arityMax` when both bounds need individual limits.

## 6. Why Is `--tag a --tag b` Not the Default Accumulation Mechanism?

When the parser encounters a key, it determines how many values that option takes based on its declared arity. A single occurrence of `--tag` already binds a group of values to it. Encountering the same key again creates a repetition case requiring a specific parser rule: accumulate, overwrite, reject, or treat as a syntax error.

Spring Shell should not be assumed to automatically choose accumulation like other frameworks. Legacy Spring Shell documentation clearly states that when using named parameters, keys must not be repeated. Therefore, do not design your application's API expecting `--tag a --tag b` to become `List.of("a", "b")`.

Example you should not rely on as a multi-value contract without a verified custom parser:

```text
artifact publish --tag stable --tag preview --tag latest
```

Use single-key syntax with multiple values according to arity:

```text
artifact publish --tag stable preview latest
```

If the application must support repeating a key for each value for compatibility with existing scripts or CLI conventions, define the exact desired behavior and check parser capabilities in your specific version. In Spring Shell 4.x, documentation provides the `CommandParser` extension point to customize command-line parsing rules when the default parser does not meet your requirements. A custom parser must clearly define how repeated keys, missing values, empty values, and duplicate errors are handled.

## 7. Aliases Are Not Multiple Occurrences

An option can have long and short names all pointing to a single parameter:

```java
@Option(
        longNames = {"tag", "label"},
        shortNames = {'t'},
        arity = OptionArity.ONE_OR_MORE) String[] tags
```

Here `--tag`, `--label`, and `-t` are ways of invoking the same option. They are the primary name and aliases, not three independent data fields.

Example:

```text
artifact publish --tag stable preview
artifact publish --label stable preview
artifact publish -t stable preview
```

Each line uses one invocation form of the option. Do not write:

```text
artifact publish --tag stable --label preview
```

expecting `--tag` and `--label` to accumulate into two appended elements. Because they are aliases of the same option, the parser has no default reason to treat them as separate lists.

## 8. Distinguishing Arity from `@Arguments`

A multi-valued option is still named data, identified by a key such as `--tag`. `@Arguments`, by contrast, collects positional arguments not mapped to an option.

In Spring Shell 4.x, you can declare an `@Arguments` parameter of array or collection type to capture remaining positional arguments:

```java
import org.springframework.shell.core.command.annotation.Arguments;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "artifact inspect")
public String inspect(
        @Option(longName = "format", shortName = 'f') String format,
        @Arguments String[] names) {
    return "format=" + format + "; names=" + String.join(", ", names);
}
```

This example collects positional arguments such as `artifact inspect alpha beta --format json`. It does not mean `@Arguments` collects repeated `--tag` occurrences into a multi-valued option.

Do not replace an option with `@Arguments` if users need an explicit named key. The two mechanisms represent different input contracts.

## 9. Legacy Annotations and Arity Limitations

Some Spring Shell 3.x applications still use the legacy `@ShellMethod` and `@ShellOption` model. This model has an integer `arity` attribute, but Spring Shell documentation notes that legacy annotations do not fully support setting a min arity like the new annotation model and programmatic model do.

Legacy example for a parameter taking three values:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class LegacyTagCommands {

    @ShellMethod(key = "tag join")
    public String join(
            @ShellOption(value = "--tag", arity = 3) String[] tags) {
        return String.join(", ", tags);
    }
}
```

In the legacy model, `arity` controls the word count accepted by the parameter under the old API. When variable arity or explicit min/max control is needed, prefer the new annotation model or `CommandRegistration` in Spring Shell 3.x. Do not mix `@ShellOption` and `@Option` in the same example because they belong to two different annotation models.

## 10. Representing Lists Without Using Arity

Another option is to pass a list as a single value containing a delimiter, for example:

```text
artifact publish --tags=stable,preview,latest
```

Then the command receives one string and splits it according to application rules, or relies on a configured converter for the array/collection type. This differs from the parser collecting multiple tokens via arity.

If splitting strings manually, define clearly:

- Whether the delimiter can appear inside an element.
- Whether whitespace around each element is preserved or trimmed.
- Whether empty elements are valid, e.g., `stable,,latest`.
- How commas are escaped if a tag name contains a comma.
- Whether duplicate values preserve order or are deduplicated.

Only use a delimited format when the data contract is documented and tested. For simple lists entered interactively in the shell, an option with explicit arity is usually easier to read and requires less custom parsing.

## 11. Option Ordering and Value Collection Boundaries

When an option accepts multiple values, command authors must account for the boundary between that list and other options.

Example:

```text
artifact publish --tag stable preview --channel production
```

The intent is for `tag` to receive `stable`, `preview`, and `channel` to receive `production`. The parser must recognize `--channel` as the next option rather than a value of `tag`.

For bounded-arity options, the parser stops once the maximum value count is reached. For `ONE_OR_MORE` or `ZERO_OR_MORE`, boundaries are normally determined by the next option or the end of the command line. Test ordering when combining multiple options and positional arguments, because positional resolution can depend on the parser and configuration.

To reduce ambiguity:

- Place multi-valued options in readable positions.
- Use descriptive option names.
- Place single-valued options cleanly after multi-valued lists.
- Do not place positional arguments directly inside an option collecting multiple values unless verified that the parser supports it.
- Use finite arity if the command has a sensible maximum count.

## 12. Testing Parser Behavior

Testing the command method directly only verifies that business logic receives an expected array or collection. It does not prove the parser properly tokenized the command line and bound the values. You need command tests executed through the parser or Spring Shell runtime.

For a `--tag` option declared with `ONE_OR_MORE`, you can build the following matrix:

| Input | Expected result |
|---|---|
| `artifact publish --tag stable` | Receives one element `stable` |
| `artifact publish --tag stable preview` | Receives two elements in order |
| `artifact publish --tag stable preview --channel prod` | `tag` receives two elements; `channel` receives `prod` |
| `artifact publish` | Reports missing option/value if option is required |
| `artifact publish --tag` | Reports missing at least one value |
| `artifact publish --tag stable preview latest qa` with max = 3 | Reports exceeding maximum value count |
| `artifact publish --tag stable --tag preview` | Confirms parser does not automatically accumulate repeated keys per application contract |

Also test option ordering:

```text
artifact publish --tag stable preview --channel prod
artifact publish --channel prod --tag stable preview
```

If both forms are documented as valid, tests must confirm identical results. If the parser does not support a certain order, help text and examples should state the rule clearly.

For custom parsers, add tests covering:

- The same key appearing multiple times.
- Different aliases of the same option appearing on one line.
- An occurrence with a missing value.
- An occurrence with an empty value.
- Values starting with a hyphen.
- Values containing spaces or delimiters.
- Repeated option with duplicate values.
- Multi-valued option placed before and after single-valued options.

## 13. Designing Duplicate-Handling Rules in Business Logic

Even when the parser does not accumulate repeated keys, a command still must decide how to handle duplicate elements inside a valid list. For example:

```text
artifact publish --tag stable preview stable
```

The list contains `stable` twice. Depending on business rules, the application may:

- Preserve all elements and their order.
- Deduplicate while keeping the first occurrence.
- Report an error so the user fixes the input.
- Normalize letter casing before comparison.

This is a business rule applied after the parser has constructed the list. Do not confuse it with the parser's repeated-key behavior. Separate the two questions: how many values the parser receives, and how the command handles duplicate values.

Example checking and normalizing inside a command:

```java
import java.util.Arrays;
import java.util.LinkedHashSet;
import java.util.Set;

@Command(command = "artifact publish")
public String publish(
        @Option(
                longNames = "tag",
                arity = OptionArity.ONE_OR_MORE) String[] tags) {
    Set<String> uniqueTags = new LinkedHashSet<>(Arrays.asList(tags));
    return "Tags: " + String.join(", ", uniqueTags);
}
```

`LinkedHashSet` removes duplicate values while preserving first-appearance order. If business rules require failing on duplicates, check collection size beforehand and throw an appropriate error instead of silently removing them.

## 14. Common Mistakes

### Repeating `--tag` and expecting the parser to build a list

Do not rely on repeated-key accumulation if the parser does not document it. Use one key with multiple values via arity, or implement a custom parser with an explicit contract.

### Declaring an array without setting an appropriate arity

The `String[]` type specifies the data shape, but the parser still needs to know how to collect values. Declare an arity matching the expected element count.

### Mistaking an alias for an independent option

`--tag` and `-t` may be two names for the same option. Use them as interchangeable invocation forms, not as two separate lists.

### Using `ONE_OR_MORE` while expecting the option to accept empty lists

`ONE_OR_MORE` requires at least one value. If an empty list is allowed, consider `ZERO_OR_MORE` and an appropriate `required` rule.

### Using an overly large arity

A greedy option can consume tokens the user intended for arguments or another part of the command. Set a reasonable max or design clear syntax boundaries.

### Testing the command method without testing the parser

Calling the Java method directly does not verify `--tag a b` syntax or missing-value errors. Test at the command execution layer.

### Confusing parser errors with business errors

Missing-value or exceeded-arity errors occur during parsing. Errors like a nonexistent tag or business-rule duplicates are detected only after the command receives the list.

## 15. Notes When Moving to Spring Shell 4.x

Spring Shell 4.x changes the command and parser model. The 4.x `@Option` annotation uses singular name attributes such as `longName` and `shortName`; the 4.0.3 `@Option` API no longer declares `arity` like the 3.x annotation model. `@Arguments` in 4.x collects positional arguments into arrays or collections, not repeated named keys.

4.x documentation provides `CommandParser` as an extension point to customize command-line parsing. If your application requires `--tag a --tag b` syntax to accumulate into a list, define the exact semantics and implement/register a custom parser using the API of your target version. Do not copy `@Option(arity = ...)` directly from 3.x into 4.x.

## 16. Checklist for Designing Multi-Valued Options

- [ ] Confirmed whether the application uses Spring Shell 3.x or 4.x.
- [ ] Distinguished key-repetition requirements from a single key taking multiple values.
- [ ] Selected an arity matching the minimum and maximum value counts.
- [ ] Parameter uses an array or collection matching the data type.
- [ ] Defined boundaries between value lists and subsequent options.
- [ ] Defined rules for absent options or missing values.
- [ ] Defined how duplicate values are handled in business logic.
- [ ] Avoided using aliases as a way to append elements to the same list.
- [ ] Tested repeated keys to verify the parser does not exhibit undocumented behavior.
- [ ] Tested through the parser/runtime, not only by calling the command method directly.
- [ ] If repeated-key accumulation is required, defined and tested a custom parser.

## 17. Self-Check

**Question 1.** How does `--tag stable preview` differ from `--tag stable --tag preview`?

**Suggested answer:** The first form is a single occurrence of the option with two values per arity. The second repeats the key; Spring Shell does not automatically accumulate two occurrences into one collection.

**Question 2.** Which question does arity answer?

**Suggested answer:** Arity determines how many values the parser collects for one option occurrence, not how many times a key may be repeated.

**Question 3.** When should you use `ONE_OR_MORE` vs. `ZERO_OR_MORE`?

**Suggested answer:** `ONE_OR_MORE` requires at least one value; `ZERO_OR_MORE` allows zero or more values.

**Question 4.** Are `--tag` and `-t` declared as aliases two separate options?

**Suggested answer:** No. They are two invocation forms of the same option and map to the same parameter.

**Question 5.** If the product must support `--tag a --tag b`, what should you do?

**Suggested answer:** Check whether the current parser supports it. If not, clearly define accumulation rules and implement a custom parser in a version with the right extension point, while testing repetition, missing values, and aliases.

## Conclusion

In Spring Shell, passing multiple values to one option and repeating a key are two different behaviors. Arity controls how many values a single occurrence of an option receives; it does not turn multiple occurrences of the same key into a list. In Spring Shell 3.x, use arrays or collections combined with `OptionArity` or min/max arity to describe multi-valued options. Do not rely on repeated-key syntax to accumulate values unless the parser documents support for it.

Document your command grammar clearly, set appropriate arity limits, distinguish aliases from independent options, and test the parser across edge cases. If your application needs custom key-repetition semantics, implement it as an explicit parser rule instead of leaving behavior to user guesswork.

## References

- [Spring Shell 3.1.3 — Arity and option parsing](https://docs.spring.io/spring-shell/docs/3.1.3/docs/index.html)
- [Spring Shell 3.4 — `@Option` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Option.html)
- [Spring Shell 3.4 — `CommandRegistration.OptionArity` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.OptionArity.html)
- [Spring Shell 3.4 — `CommandRegistration` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.html)
- [Spring Shell 4.x — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4.x — `@Option` API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
