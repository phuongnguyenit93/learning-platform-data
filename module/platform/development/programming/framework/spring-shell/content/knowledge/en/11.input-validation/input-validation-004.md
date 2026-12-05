# Empty Strings, Blank Strings, and Absent Options

When a command accepts a `String` parameter, three input states must be distinguished: the user does not pass the option, the user passes an empty string (`""`), and the user passes a string containing only whitespace characters such as spaces. These three states can carry different business meanings, so they should not automatically be treated as the same thing.

For example, in a profile update command, the `--nickname` option might be interpreted as follows:

- Absent: keep the current nickname unchanged.
- Present with an empty value: clear the nickname.
- Present with a whitespace-only value: invalid input.
- Present with text: update the nickname to that value.

Spring Shell converts the command line into parameter values before invoking the command. The developer must decide the policy for handling each state once the value is received.

## Three States of a String

In Java, `null`, an empty string, and a blank string are three distinct values:

| State | Java Value | `isEmpty()` | `isBlank()` | Meaning |
|---|---|---:|---:|---|
| Option absent | `null` (when option is optional with no default) | Cannot invoke | Cannot invoke | User supplied no value |
| Empty string | `""` | `true` | `true` | A String exists with length 0 |
| Whitespace-only string | `"   "` | `false` | `true` | Has characters, but no non-whitespace content |
| String with content | `"Lan"` | `false` | `false` | Has at least one non-whitespace character |

Key points to remember:

- `null` represents the absence of a String object.
- `""` is a String object of length 0.
- `"   "` has length greater than 0, yet contains only whitespace.

Never call `isEmpty()` or `isBlank()` before checking for `null`; otherwise, the command can throw a `NullPointerException` when the user omits the option.

## How Does Spring Shell Read These Values?

In Spring Shell 4.0.4, the parser splits input into words on whitespace. If a value needs to contain spaces, wrap the entire value in single or double quotes. Surrounding quotes are stripped when the parser produces the value.

Suppose a command accepts the `--nickname` option:

```text
shell:>profile-update
```

The option does not appear on the command line.

```text
shell:>profile-update --nickname=""
```

The option is present and its value is an empty string.

```text
shell:>profile-update --nickname="   "
```

The option is present and its value contains three spaces. Quotes tell the parser to preserve the inner spaces as a single value.

```text
shell:>profile-update --nickname="Lan Nguyen"
```

The option is present and its value is `Lan Nguyen`, including the space in the middle.

For a String option, writing only the option name without a value—such as `profile-update --nickname`—is a missing option value error. This is not how an absent option is represented. To omit an option, leave `--nickname` out of the command line entirely.

| Invocation | Input Meaning |
|---|---|
| `profile-update` | `nickname` not passed |
| `profile-update --nickname=""` | Empty String passed |
| `profile-update --nickname="   "` | Space-only String passed |
| `profile-update --nickname="Lan Nguyen"` | String with content and spaces passed |
| `profile-update --nickname` | Missing value for String option |

These examples use the Spring Shell 4.0.4 parser syntax. When a project uses a custom parser or upgrades/downgrades versions, test empty values and quoting inside the application's integrated shell.

## Optional Options and Received Values in Spring Shell 4.x

`@Option` in Spring Shell 4.x has a `required` attribute; its default is `false`. When an optional option is not passed and no default value is declared, reference-type parameters such as `String` receive `null` from Spring Shell 4.0.1 onward.

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ProfileCommands {

    @Command(name = "profile-show")
    public String show(
            @Option(longName = "nickname", required = false) String nickname) {

        if (nickname == null) {
            return "No nickname filter.";
        }
        if (nickname.isEmpty()) {
            return "Nickname filter is an empty string.";
        }
        if (nickname.isBlank()) {
            return "Nickname filter contains only whitespace.";
        }
        return "Searching by nickname: " + nickname;
    }
}
```

The method above shows the required check order: check `null` first, then check empty strings and blank strings. Because `isBlank()` returns `true` for both `""` and whitespace-only strings, check `isEmpty()` first if business logic needs to distinguish those two cases.

### Note on Behavior Change Between 4.0.0 and 4.0.1

Spring Shell 4.0.0 briefly had an unintended change where an omitted String option received `""` instead of `null`, differing from 3.x behavior. This issue was tracked in issue #1273 and fixed in commit `6ad1448`: when no `defaultValue` is set, reference types receive `null` while primitive types receive the Java type's default value. The fix shipped in the 4.0.1 line.

Therefore, when reading older code or investigating differing behavior across environments, verify the exact Spring Shell version. Do not rely on behavior observed on 4.0.0 to draw conclusions about later 4.x releases.

### When `defaultValue` Is Declared

If `defaultValue` is declared, Spring Shell uses that value when the user omits the option:

```java
@Command(name = "report-list")
public String list(
        @Option(longName = "status", defaultValue = "active") String status) {
    return "Filtering reports by status: " + status;
}
```

When calling `report-list`, the method receives `"active"`. When calling `report-list --status=archived`, the method receives `"archived"`.

A default value changes the meaning of an absent option: the parameter is no longer `null` to indicate omission. If business logic must clearly distinguish “not passed” from “explicitly passed the default value”, consider omitting the default on that parameter and handling `null` inside the command. A default value is a command policy, not proof that the user entered the option.

## Handling Whitespace and String Normalization

`String.isBlank()` checks whether a string is empty or contains only whitespace characters. This method is suitable when business rules require at least one content character.

```java
String value = "   ";

if (value == null) {
    // User did not pass the option.
} else if (value.isEmpty()) {
    // User passed an empty string.
} else if (value.isBlank()) {
    // User passed whitespace characters, with no content.
} else {
    // Has actual content.
}
```

If business logic treats empty strings and whitespace-only strings identically, you can normalize with `strip()` after handling `null`:

```java
String normalized = value == null ? null : value.strip();

if (normalized == null || normalized.isEmpty()) {
    // No content to search for.
} else {
    // Use normalized value for the query.
}
```

`strip()` removes leading and trailing whitespace according to `Character.isWhitespace` rules. It does not remove spaces between words. For example, `"  Lan Nguyen  "` becomes `"Lan Nguyen"`.

Do not automatically trim every input. For some data, whitespace is meaningful or must be preserved verbatim, such as note contents, password strings, or formatted text. Define a clear normalization policy for each parameter.

Note that `isBlank()` and `strip()` rely on Java's whitespace definition (`Character.isWhitespace`). Special Unicode whitespace characters, such as non-breaking spaces, may require custom normalization rules if the application receives text copied from documents or browsers.

## Choosing the Right Validation

Spring Shell integrates Bean Validation and performs parameter checks before invoking the command. Choose constraints matching your policy on whether an option may be absent, empty, or whitespace-only.

| Constraint | `null` | `""` | `"   "` | When to Use |
|---|---:|---:|---:|---|
| `@NotNull` | Invalid | Valid | Valid | Requires a String object, regardless of content |
| `@NotEmpty` | Invalid | Invalid | Valid | Disallows null or length 0 |
| `@NotBlank` | Invalid | Invalid | Invalid | Requires at least one non-whitespace character |
| `@Size(min = 1)` | Valid | Invalid | Valid | Allows null but forbids length-0 strings |

### Option Required and Must Not Be Empty or Blank

When an option is required, combine `required = true` to require the user to supply the option and `@NotBlank` to validate its content:

```java
import jakarta.validation.constraints.NotBlank;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "user-create")
public String create(
        @Option(longName = "name", required = true)
        @NotBlank(message = "User name must not be empty or whitespace-only")
        String name) {
    return "Created user: " + name;
}
```

The two validation layers serve distinct roles:

- `required = true` requires the `--name` option to appear.
- `@NotBlank` rejects `null`, `""`, and whitespace-only strings before the command executes.

### Optional Option That Must Have Content When Present

Do not place `@NotBlank` directly on an optional option if omitting it is valid. `@NotBlank` also rejects `null`, so omitting the option would fail validation.

Instead, check the condition inside the command or use a custom constraint with matching semantics:

```java
@Command(name = "customer-search")
public String search(
        @Option(longName = "email", description = "Email used to filter results") String email) {

    if (email == null) {
        return "Searching customers without an email filter.";
    }
    if (email.isBlank()) {
        throw new IllegalArgumentException("Email must not be empty or whitespace-only.");
    }

    return "Searching customers by email: " + email;
}
```

In this example, omitting `--email` is valid; passing `--email=""` or `--email="   "` is invalid. If an empty string should mean clearing a filter or deleting data, handle it separately with `isEmpty()` before `isBlank()`.

### Distinguishing `@NotEmpty` and `@NotBlank`

These two constraints are frequently confused:

- `@NotEmpty` only requires the value to be non-`null` and have length greater than 0. The string `"   "` is still valid.
- `@NotBlank` requires at least one non-whitespace character. Both empty strings and whitespace-only strings are invalid.

For instance, an identifier `"   "` should not be accepted just because its length is greater than 0. In this case, `@NotBlank` captures the rule accurately.

## Three-State Handling Pattern in Business Logic

A profile update command can use three states to express operations clearly:

```java
@Command(name = "profile-update")
public String update(
        @Option(longName = "nickname", description = "New nickname; empty string to clear")
        String nickname) {

    if (nickname == null) {
        return "Keeping current nickname.";
    }
    if (nickname.isEmpty()) {
        profileService.clearNickname();
        return "Nickname cleared.";
    }
    if (nickname.isBlank()) {
        throw new IllegalArgumentException("Nickname must not contain only whitespace.");
    }

    profileService.updateNickname(nickname.strip());
    return "Nickname updated.";
}
```

`profileService` is a business service defined by the application. State mapping in this example:

| Command | Parameter Value | Action |
|---|---|---|
| `profile-update` | `null` | Keep current nickname |
| `profile-update --nickname=""` | `""` | Clear nickname |
| `profile-update --nickname="   "` | Blank string | Reject input |
| `profile-update --nickname="Lan"` | `"Lan"` | Update nickname |

This pattern works well for partial updates. However, if the business API does not need to distinguish “keep unchanged” from “clear”, you can choose a simpler rule, such as treating both `null` and blank strings as having no filter.

## Testing Input Cases

Test the parser and command with inputs representing each state:

| Input | Expected Value in Command | Outcome to Verify |
|---|---|---|
| `customer-search` | `null` | Optional option omitted |
| `customer-search --email=""` | `""` | Empty string distinguished from null |
| `customer-search --email="   "` | Three-space string | Whitespace inside quotes is preserved |
| `customer-search --email="a@b.test"` | `"a@b.test"` | Normal value passed accurately |
| `customer-search --email` | Command does not succeed | Parser reports missing value for String option |
| `user-create` | Method not executed | Required option is missing |
| `user-create --name=""` | Validation fails | `@NotBlank` rejects empty string |
| `user-create --name="   "` | Validation fails | `@NotBlank` rejects blank string |

When testing, verify both the value received by the method and the shell's response. Calling the Java method directly does not verify whether the parser preserves empty strings or quoted whitespace.

Test suites should cover:

1. Option absent, with and without `defaultValue`.
2. Option present with a quoted empty value.
3. Option present with one or more spaces inside quotes.
4. Option with leading/trailing spaces and spaces between words.
5. Option missing a value and omitted required option.
6. Validation with `@NotNull`, `@NotEmpty`, `@NotBlank`, or custom logic.
7. Behavior on the exact Spring Shell version declared by the project.

## Common Errors

| Symptom | Possible Cause | How to Handle |
|---|---|---|
| `NullPointerException` when calling `isBlank()` | Optional option absent and value is `null` | Check `null` first |
| Option omitted yet method receives `""` | Project uses Spring Shell 4.0.0 or custom default/conversion logic | Check version; reference-type null fix shipped in 4.0.1 |
| `@NotBlank` causes optional option to fail when omitted | Constraint also rejects `null` | Remove `@NotBlank` or replace with conditional check when option is present |
| `@NotEmpty` still accepts spaces | Constraint only checks null and length | Use `@NotBlank` or `isBlank()` if whitespace is invalid |
| Spaces in value disappear or split into tokens | Value was not quoted | Use `--option="multiple words"` |
| `--option` reports missing value | String option declared without a value token | Supply a value, use `--option=""` if empty string is intended, or omit the option entirely to represent absence |
| Data unexpectedly altered | Blanket `trim()`/`strip()` applied to every parameter | Normalize only according to each business field's rules |

## String Input Handling Workflow

When designing a command with String options, define the meaning of each state up front and implement in order:

1. Decide whether the option is required or optional.
2. If optional, decide whether absence means skip, use default, or keep existing data.
3. Decide whether an empty string is valid or means clearing data.
4. Decide whether whitespace-only strings are valid or must be rejected.
5. Use `required`, `defaultValue`, and Bean Validation matching that policy.
6. Check `null` before calling methods on String.
7. Normalize whitespace only when business rules permit.
8. Write integration tests for absent, empty, blank, and valid text.

By clearly separating these states, commands handle user intent accurately while preventing empty inputs from accidentally overwriting existing data or whitespace-only inputs from slipping past validation.

## References

- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html): word splitting, quoting, escaping, and option values.
- [Spring Shell 4.0.4 API — Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html): `required` and `defaultValue` attributes.
- [Spring Shell 4.0.4 — Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html): Bean Validation on command parameters and pre-execution validation.
- [Spring Shell 3.4.1 — Optional Value](https://docs.spring.io/spring-shell/reference/options/optional.html): declaring optional and mandatory options in 3.x models.
- [Spring Shell 3.4.1 — Default Value](https://docs.spring.io/spring-shell/reference/options/default.html): behavior when an option is omitted and has a default value.
- [Spring Shell issue #1273](https://github.com/spring-projects/spring-shell/issues/1273): regression in 4.0.0 where absent String options received an empty string instead of null.
- [Spring Shell commit 6ad1448](https://github.com/spring-projects/spring-shell/commit/6ad1448a44629cc35b4e3e95c6c3a9e3b20010fc): fix for default behavior of options without default value for reference types.
- [Jakarta Validation 3.1 — @NotBlank](https://jakarta.ee/specifications/bean-validation/3.1/apidocs/jakarta/validation/constraints/NotBlank.html): constraint requiring a non-null value with at least one non-whitespace character.
- [Jakarta Validation 3.1 — @NotEmpty](https://jakarta.ee/specifications/bean-validation/3.1/apidocs/jakarta/validation/constraints/NotEmpty.html): constraint rejecting null and empty values.
