# `ShellOption.NULL` and Legacy 3.x Conventions

In the legacy annotation model of Spring Shell 3.x, `@ShellOption` uses the `defaultValue` attribute to determine what happens when the user does not pass an option. A special value is `ShellOption.NULL`: it marks an option as optional and tells Spring Shell to pass Java `null` to the parameter if the user omits that option.

This point is easy to confuse because `ShellOption.NULL` and `ShellOption.NONE` have opposite meanings. `NULL` means *there is a default value and that value is null*; `NONE` means *there is no default value*, so the parameter is required. This lesson explains that convention in the legacy `@ShellComponent`, `@ShellMethod`, and `@ShellOption` annotations of Spring Shell 3.x, while distinguishing it from the newer annotation model.

## 1. Why Is `ShellOption.NULL` Needed?

A command can accept both required and optional data. For example, when searching for users, email might not be supplied; if there is no email, the command filters by status or returns a default list.

Java needs to represent two situations:

- The user passed a value, e.g., `--email linh@example.com`.
- The user omitted the `--email` option, so the method receives `null`.

In the legacy annotation model, `@ShellOption` does not have a `required = false` attribute. The way to mark an option as optional is to set `defaultValue = ShellOption.NULL`:

```java
@ShellMethod(key = "user search")
public String search(
        @ShellOption(value = "--email", defaultValue = ShellOption.NULL)
        String email) {

    if (email == null) {
        return "Search users without filtering by email";
    }

    return "Search users by email " + email;
}
```

The two invocations produce two different results:

```text
shell:> user search --email linh@example.com
Search users by email linh@example.com

shell:> user search
Search users without filtering by email
```

When `--email` is absent, Spring Shell passes `null` to the `email` parameter. The method can check `email == null` to pick the appropriate handling branch.

## 2. Distinguishing `ShellOption.NULL`, `ShellOption.NONE`, and Regular Default Values

`ShellOption.defaultValue()` is a string converted to the parameter type. Spring Shell defines two special markers to distinguish "no default" from "default is null".

| Declaration | Behavior when user omits option | Status |
| --- | --- | --- |
| `@ShellOption()` | No default value; missing option is an error | Required |
| `@ShellOption(defaultValue = ShellOption.NONE)` | No default value; missing option is an error | Required |
| `@ShellOption(defaultValue = ShellOption.NULL)` | Assigns Java `null` to the parameter | Optional |
| `@ShellOption(defaultValue = "ACTIVE")` | Assigns the string `ACTIVE`, then converts to parameter type | Has default value |

`ShellOption.NONE` is the default value of the `defaultValue` attribute; therefore, declaring `@ShellOption()` already means the parameter is required. Normally you do not need to write `defaultValue = ShellOption.NONE` explicitly unless you want to emphasize the convention in examples or documentation.

Example comparing the three declarations:

```java
@ShellMethod(key = "user inspect")
public String inspect(
        @ShellOption(value = "--id") Long id,
        @ShellOption(value = "--email", defaultValue = ShellOption.NULL) String email,
        @ShellOption(value = "--status", defaultValue = "ACTIVE") String status) {

    return "id=" + id + ", email=" + email + ", status=" + status;
}
```

When calling `user inspect --id 42`, `id` is supplied by the user, `email` receives `null`, and `status` receives `ACTIVE`. If `--id` is omitted, the shell reports a missing required parameter and does not call the method without a valid user ID.

Do not replace `ShellOption.NULL` with the string literal `"null"`. The string `"null"` is ordinary text data, and for a `String` parameter, the method receives the exact four characters `n`, `u`, `l`, `l`; it is not Java `null`. Use the constant `ShellOption.NULL` so the framework recognizes the special marker.

## 3. Practical Example: Searching with Multiple Optional Options

Search commands often have several optional filters. If all filters are omitted, the command can return a default list; if the user passes a filter, the command applies that filter.

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class UserSearchCommands {

    @ShellMethod(key = "user search", value = "Search users by filters.")
    public String search(
            @ShellOption(value = "--email", defaultValue = ShellOption.NULL)
            String email,
            @ShellOption(value = "--status", defaultValue = "ACTIVE")
            String status,
            @ShellOption(value = "--min-age", defaultValue = ShellOption.NULL)
            Integer minAge) {

        StringBuilder result = new StringBuilder("Filters: status=")
                .append(status);

        if (email != null) {
            result.append(", email=").append(email);
        }

        if (minAge != null) {
            result.append(", minAge=").append(minAge);
        }

        return result.toString();
    }
}
```

Illustrative invocations:

```text
shell:> user search
Filters: status=ACTIVE

shell:> user search --email linh@example.com
Filters: status=ACTIVE, email=linh@example.com

shell:> user search --status DISABLED --min-age 21
Filters: status=DISABLED, minAge=21

shell:> user search --email linh@example.com --status DISABLED --min-age 21
Filters: status=DISABLED, email=linh@example.com, minAge=21
```

In this example, `email` and `minAge` can receive `null`; `status` always has a value because its default is `ACTIVE`. `Integer` is used for `minAge` so it can represent the case where no value is passed. If `int` were used, Java could not store `null` in the primitive parameter.

## 4. Use Reference Types When a Value Can Be Null

`ShellOption.NULL` instructs the framework to pass `null` when the option is omitted. Therefore, the parameter must have a data type that can accept `null`.

| Parameter type | Can accept `null`? | Usage suggestion |
| --- | --- | --- |
| `String` | Yes | Suitable for optional strings |
| `Integer`, `Long`, `Double` | Yes | Suitable for numbers that may not be provided |
| `Boolean` | Yes | Can distinguish null state from true/false if syntax and arity are configured appropriately |
| Enum | Yes | Can be used when an enum choice is optional |
| `int`, `long`, `double`, `boolean` | No | Do not use if handling logic needs to receive Java `null` |

Example recommending a wrapper type:

```java
@ShellMethod(key = "user find")
public String find(
        @ShellOption(value = "--age", defaultValue = ShellOption.NULL)
        Integer age) {

    if (age == null) {
        return "No age limit";
    }

    return "Find users aged " + age + " and above";
}
```

If `int age` is declared while configuration requests a default value of null, the primitive type cannot represent that result. Switch to `Integer` or choose a domain-meaningful default value such as `0` if `0` actually makes sense in the data domain.

For booleans, pay extra attention to arity rules. Legacy `@ShellOption` often infers boolean options as flags requiring no value; `boolean` and `Boolean` can behave differently when the option is omitted or passed directly. If you need to clearly distinguish "not provided", "true", and "false", test the syntax with the wrapper type `Boolean` in your project's exact Spring Shell version and specify arity explicitly when needed.

## 5. `ShellOption.NULL` Does Not Make the Value After an Option Optional

There are two separate questions when designing an option:

1. **Is the option required to appear?** `ShellOption.NULL` answers this question in the legacy annotation model.
2. **When the option appears, how many words does it take as its value?** The `arity` attribute controls the number of words consumed by the parser.

For a `String` parameter, the default arity is usually one. Thus, `ShellOption.NULL` means the user can omit the entire option; it does not mean the user can enter the option name with no value following it.

For example, the declaration:

```java
@ShellOption(value = "--email", defaultValue = ShellOption.NULL)
String email
```

has the following usages:

```text
user search
user search --email linh@example.com
```

If the user types `user search --email` without a following value, the parser still processes it according to the parameter's arity. That is a missing-value error for an option that appeared, which differs from omitting the option entirely.

If you want an option to be allowed without an accompanying value, study `arity` and the behavior of the corresponding data type. Do not use `ShellOption.NULL` as a substitute for arity configuration.

## 6. Distinguishing Null, Empty Strings, and Default Values

In business logic, these three states have different meanings:

| Input state | Meaning | Example handling |
| --- | --- | --- |
| Option not passed | Parameter receives `null` when using `ShellOption.NULL` | Skip the email filter |
| Empty string passed | User passed a string value with zero characters | May reject or normalize to no filter |
| Option with regular default not passed | Parameter receives configured default value | Use `ACTIVE` status |

Do not check every case with `isEmpty()` alone. For an optional parameter, clearly define whether the application treats an empty string as not provided or as invalid input. If needed, normalize the string before calling the service:

```java
String normalizedEmail = email == null || email.isBlank()
        ? null
        : email.trim();
```

When values are passed to the service, keep a consistent convention: `null` means no filter applied; a non-empty string means filter by that value. This prevents one layer from treating `null` as "unrestricted" while another layer treats it as an error.

## 7. Distinguishing Legacy `@ShellOption` from the New `@Option` Annotation

Spring Shell 3.x has two annotation models. `ShellOption.NULL` belongs exclusively to the legacy annotation model using `@ShellMethod` and `@ShellOption` in package `org.springframework.shell.standard`.

| Model | How to declare an optional option | Notes |
| --- | --- | --- |
| Legacy 3.x | `@ShellOption(defaultValue = ShellOption.NULL)` | Uses marker to represent null default |
| New annotation 3.x | `@Option(required = false)` | Uses `required` attribute to mark as optional |
| Programmatic 3.x | `.required(false)` | Declares optionality on `CommandRegistration` |

New annotation example in Spring Shell 3.x:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;

@Command(command = "user search")
public String search(@Option(longNames = "email", required = false) String email) {
    return email == null
            ? "Find users without email filter"
            : "Find by email " + email;
}
```

Do not translate `ShellOption.NULL` into `@Option(defaultValue = "NULL")`. In the new annotation, use `required = false`; if a specific default value is needed, use `defaultValue` with appropriate content.

When upgrading to a Spring Shell generation that no longer includes legacy annotations, migrate commands to the new annotation model and explicitly declare `required = false`. Do not carry `org.springframework.shell.standard.ShellOption` imports into an API that no longer supports the legacy model.

## 8. Common Mistakes

| Symptom | Cause | Solution |
| --- | --- | --- |
| Option omitted but shell still reports missing parameter | `defaultValue` is still the default `ShellOption.NONE` | Use `defaultValue = ShellOption.NULL` if the parameter is truly optional |
| Method receives string `"null"` | Used `defaultValue = "null"` instead of the marker | Use the `ShellOption.NULL` constant |
| Cannot assign null to parameter | Used primitive type such as `int` or `boolean` | Use wrapper types such as `Integer` or `Boolean` when null is needed |
| Typing `--email` but parser reports missing value | Option appeared, yet arity still requires a value | Pass a value after the option or configure arity as needed |
| Using `ShellOption.NULL` with `@Option` | Mixing legacy and new annotations | Use `@Option(required = false)` in the new model |
| Option omitted and business logic behaves wrongly | Forgot to check `null` before using the parameter | Define a branch for absent data before calling the service |

## 9. Checklist When Using `ShellOption.NULL`

- Confirm the command uses the legacy annotation model of Spring Shell 3.x.
- Use `@ShellOption(defaultValue = ShellOption.NULL)` for optional parameters that should receive Java `null`.
- Keep `@ShellOption()` or `ShellOption.NONE` for required parameters.
- Use a regular default if business logic needs a concrete fallback value.
- Use reference types instead of primitives if the value can be null.
- Distinguish omitting the entire option from passing the option without a value required by arity.
- Define how empty strings and null are handled in the command/service.
- If using the new annotations, declare `@Option(required = false)` instead of `ShellOption.NULL`.

## References

- [Spring Shell 3.4.1 — Optional Value](https://docs.spring.io/spring-shell/reference/3.4/options/optional.html)
- [Spring Shell — ShellOption API](https://docs.spring.io/spring-shell/docs/current/api/org/springframework/shell/standard/ShellOption.html)
- [Spring Shell 3.4.1 — Types](https://docs.spring.io/spring-shell/reference/3.4/options/types.html)
- [Spring Shell 3.4 — Reading Docs: Legacy and New Annotation Models](https://docs.spring.io/spring-shell/reference/3.4/basics/reading.html)
- [Spring Shell 3.4 — Arity](https://docs.spring.io/spring-shell/reference/3.4/options/arity.html)
