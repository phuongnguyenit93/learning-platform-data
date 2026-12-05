# Distinguishing Omitted Values, Empty Strings, and Null Values

When building a CLI, a parameter can be absent from the command line, present with an empty string value, or hold a Java `null` value. These three cases have different meanings. Merging them into a single "no content" case can cause a command to accidentally delete data, overwrite existing values, or skip an update request.

For example, a command that updates a profile note might need three distinct behaviors:

- User omits `--note`: keep the current note unchanged.
- User passes `--note=""`: update the note to an empty string.
- User requests to clear the note: update the Java value to `null`.

Spring Shell provides APIs to detect whether an option or argument appeared in the invocation while preserving the input value. This lesson explains how to distinguish the three states, how they map to Java, and how to design commands without losing data semantics.

## 1. Three Non-Interchangeable States

Consider a `String` option named `note`:

| State | Example invocation | Value in Java | Meaning |
|---|---|---|---|
| Not passed | `profile` | `null` if the option is optional and has no default | The user provided no instruction for this field |
| Empty string passed | `profile --note=""` | `""` | The user actively supplied a zero-length value |
| Literal `null` passed | `profile --note=null` | `"null"` | The user passed the four characters n, u, l, l |
| Java null value | No corresponding CLI token | `null` | Java reference points to no object |

On a command line, the terminal transmits text. Therefore, typing `null` does not automatically create a Java null reference. The parser receives the character string `"null"`; the application only converts it to null if it explicitly defines such a mapping rule.

An empty string is also a real value. It can mean "clear content to empty", "no label", or "overwrite with an empty value". Do not automatically replace `""` with null if business logic needs to distinguish these two states.

## 2. How Spring Shell 4.x Handles Omitted Options

For an optional option with no default value, the current behavior in Spring Shell 4.0.1 and later is:

- Reference parameters such as `String`, `Boolean`, or `Integer` receive `null` when the user omits the option.
- Primitive parameters such as `boolean` or `int` receive Java's default values, `false` or `0` respectively.
- If `defaultValue` is declared, the command receives the default value when the user omits the option.
- If `required = true` is declared, omitting the option makes the input invalid and the command is not executed.

There is a historical difference to note when upgrading. In Spring Shell 3.x, an omitted String option had the value null. Spring Shell 4.0.0 returned an empty string in this case; that compatibility bug was fixed in 4.0.1. Issue #1273 documents this change: when no default value is declared, reference types return to the null default value. Issue #1262 also led to using Java's default values for primitive types. Check your application's actual version if the command runs on 4.0.0.

Example command with an optional option:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ProfileCommands {

    @Command(name = "profile")
    public String profile(
            @Option(longName = "note") String note) {

        if (note == null) {
            return "No instruction to update note.";
        }
        if (note.isEmpty()) {
            return "Note was passed as an empty string.";
        }
        return "New note: " + note;
    }
}
~~~

With Spring Shell 4.0.1 and later, invoking `profile` passes null to the `note` parameter. Invoking `profile --note=""` passes an empty string to the parameter. The command can handle the two cases in separate branches.

## 3. Passing an Empty String Explicitly

To send an empty value, place a pair of quotes immediately after the equals sign or after the option name:

~~~text
profile --note=""
profile --note ''
~~~

The outer quotes are stripped by the parser. The value received by the command is a `String` of length 0:

~~~java
String note = "";

note != null;       // true
note.isEmpty();     // true
note.length() == 0; // true
~~~

Do not confuse an empty string with a whitespace-only string:

| Value | `isEmpty()` | `isBlank()` |
|---|---:|---:|
| `null` | Cannot call directly | Cannot call directly |
| `""` | `true` | `true` |
| `"   "` | `false` | `true` |
| `"note"` | `false` | `false` |
| `"null"` | `false` | `false` |

Before calling `isEmpty()` or `isBlank()`, you must check for null. For example:

~~~java
if (note == null) {
    // Option was not passed.
} else if (note.isEmpty()) {
    // Option was passed with an empty string.
} else if (note.isBlank()) {
    // Option has characters, but all are whitespace.
} else {
    // Option has content.
}
~~~

## 4. Literal `null` on the Command Line Is Not Java `null`

When the user invokes:

~~~text
profile --note=null
~~~

For a String parameter, the value received is `"null"`:

~~~java
String note = "null";

note == null;       // false
"null".equals(note); // true
~~~

The same applies to strings like `"NULL"` or `"Null"`; Java does not automatically convert them to null. For parameters of other types, a converter may reject that string if it is not a valid value for the target type.

Avoid using the word `null` as an implicit convention to delete data unless that syntax is explicitly defined by the product. If a user genuinely wants to store the text `null`, such a convention would misinterpret a valid value.

If an explicit clear operation is needed, create a dedicated option like `--clear-note=true` or a separate command like `profile clear-note`. Then the application explicitly assigns null in code; the terminal does not need to mimic a Java reference.

## 5. Using CommandContext to Detect Whether an Option Was Passed

Method parameter values help process data, but sometimes you need to know whether the user actually typed the option. For example, a command declares `defaultValue` as `guest`. When the user omits the option, the method parameter receives `guest`; when the user explicitly passes `--name=guest`, the parameter receives the exact same string. Looking only at the bound parameter cannot distinguish between the two invocations.

In Spring Shell 4.x, you can use `CommandContext` to inspect the parsed data:

~~~java
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ProfileCommands {

    @Command(name = "inspect-note")
    public String inspectNote(
            CommandContext context,
            @Option(longName = "note", defaultValue = "guest") String note) {

        CommandOption parsedOption =
                context.getOptionByLongName("note");

        if (parsedOption == null) {
            return "--note not passed; bound value is: " + note;
        }

        String rawValue = parsedOption.value();
        if (rawValue == null) {
            return "Option is present but has no string value.";
        }
        if (rawValue.isEmpty()) {
            return "User passed an empty string.";
        }
        return "User passed: " + rawValue;
    }
}
~~~

`getOptionByLongName("note")` returns the option recognized in the invocation or null if not found. Thus:

- A null result indicates the option did not appear in the parsed input.
- A `CommandOption` with `value()` equal to `""` indicates the option was passed with an empty string.
- A `CommandOption` with `value()` equal to `"null"` indicates the user passed the text null.

`CommandOption.value()` is marked nullable in the API. Therefore, even after finding the option object, check `value` before calling String methods.

If a command needs to distinguish user-entered input from a bound default value, inspect `CommandContext` or `ParsedInput`. Do not infer the "was passed" state merely from the method parameter being non-null.

## 6. Arguments Also Have Presence and Value States

Arguments are positional data. For example:

~~~java
@Command(name = "report")
public String report(
        CommandContext context,
        @Argument(index = 0, defaultValue = "monthly") String period) {

    CommandArgument parsedArgument =
            context.getArgumentByIndex(0);

    if (parsedArgument == null) {
        return "Report period not passed; using bound value: " + period;
    }

    return "Passed report period: " + parsedArgument.value();
}
~~~

Calling `report` provides no argument at index 0; the default value is bound to the `period` parameter. Calling `report ""` supplies an argument that is an empty string. When you need to distinguish whether the user supplied an argument, check `getArgumentByIndex(0)` in `CommandContext`.

Do not equate an empty argument with an omitted argument. With commands that take multiple arguments, keeping track of indices and presence state is especially important because each position can carry a different meaning.

## 7. required, defaultValue, and Validation Solve Different Problems

These three mechanisms have distinct purposes:

| Mechanism | Question answered | Example |
|---|---|---|
| `required = true` | Must the user provide the option? | Destination path is mandatory |
| `defaultValue` | If omitted, what value does the command use? | Default format is `csv` |
| Bean Validation | Is the supplied value valid? | Reject empty or whitespace-only strings |

`required = true` checks option presence. If business rules require actual content, add validation such as `@NotBlank`:

~~~java
import jakarta.validation.constraints.NotBlank;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;

@Command(name = "set-owner")
public String setOwner(
        @Option(longName = "name", required = true)
        @NotBlank
        String name) {
    return "New owner: " + name;
}
~~~

Distinguishing the constraints:

- `@NotNull` rejects null but still accepts empty strings.
- `@NotEmpty` rejects null and empty strings, but still accepts whitespace-only strings.
- `@NotBlank` rejects null, empty strings, and whitespace-only strings.

Spring Shell integrates Bean Validation and runs constraints on parameters before executing the command. The application must have a corresponding Bean Validation implementation on the classpath.

## 8. Business Example: Updating or Clearing a Note

In data update APIs, the three states are typically mapped as follows:

| CLI input | Business action |
|---|---|
| Neither `--note` nor `--clear-note` passed | Keep current note unchanged |
| `--note=""` | Overwrite note with an empty string |
| `--note="New content"` | Overwrite with new content |
| `--clear-note=true` | Clear note, store Java null |

Example:

~~~java
@Component
class ProfileCommands {

    private final ProfileService profileService;

    ProfileCommands(ProfileService profileService) {
        this.profileService = profileService;
    }

    @Command(name = "profile update-note")
    public String updateNote(
            CommandContext context,
            @Option(longName = "note") String note,
            @Option(longName = "clear-note", defaultValue = "false")
            boolean clearNote) {

        CommandOption noteOption =
                context.getOptionByLongName("note");
        boolean noteWasProvided = noteOption != null;

        if (clearNote && noteWasProvided) {
            throw new IllegalArgumentException(
                    "Choose either --note or --clear-note, not both.");
        }

        if (clearNote) {
            profileService.updateNote(null);
            return "Note cleared.";
        }

        if (noteWasProvided) {
            profileService.updateNote(note);
            return note.isEmpty()
                    ? "Note updated to an empty string."
                    : "Note updated.";
        }

        return "Note unchanged.";
    }
}
~~~

Illustrative commands:

~~~text
profile update-note
profile update-note --note=""
profile update-note --note="Call back on Friday"
profile update-note --clear-note=true
~~~

The command only calls `updateNote(null)` when the user selects the explicit clear action. If the user does not pass the option, the service is not called and existing data is preserved. If the user passes an empty string, the service receives that exact empty string.

## 9. Testing All Three States

When testing a command, do not only test the case with content. Separately test each state:

| Command sent | Expected result |
|---|---|
| `profile update-note` | Service receives no update request |
| `profile update-note --note=""` | Service receives `""` |
| `profile update-note --note=null` | Service receives the string `"null"` |
| `profile update-note --clear-note=true` | Service receives Java null |
| `profile update-note --note="   "` | Validation or business rule handles whitespace as required |
| `profile update-note --note="New" --clear-note=true` | Command reports parameter conflict |

With `ShellTestClient`, send each command line independently and assert the output or interactions with the mock service. When verifying value preservation, assertions must distinguish `null`, `""`, and `"null"`; do not use generic assertions that only check "no text".

In addition to command tests, test the service separately to guarantee:

- No update is triggered when the field is not passed.
- Empty strings are saved faithfully as supplied input.
- Null is stored when there is an explicit clear request.
- The string `"null"` is not automatically converted to null unless specified by business rules.

## 10. Common Errors

| Symptom | Cause | Solution |
|---|---|---|
| Option omitted but code receives an empty string | Using Spring Shell 4.0.0 or custom logic replacing null with `""` | Upgrade to 4.0.1 or later and check where data is normalized |
| Cannot distinguish omitted from default value | Only checking the bound method parameter | Use `CommandContext` to check if the option appeared in the invocation |
| Typing `--note=null` but code does not receive null | Parser receives the literal string `"null"` | Use a dedicated clear option and assign null in code |
| Empty string treated as valid | Only checking null or using `@NotNull` | Use `@NotEmpty` or `@NotBlank` as required |
| Whitespace string passes validation | Using `@NotEmpty` | Use `@NotBlank` if whitespace is not allowed |
| Cannot clear a field during update | Command merges "not passed" and "clear" into one state | Add an explicit clear option or command |
| Default value overwrites an empty selection | Code replaces every blank value with the default | Apply the default only when the option was truly not passed |

## 11. Practice Exercise

Create a `settings set-timezone` command with `--zone` and `--clear` options:

- If neither option is passed, keep the current timezone unchanged.
- If `--zone=""` is passed, the command must receive the empty string and report an error because a timezone cannot be empty.
- If `--zone=Asia/Ho_Chi_Minh` is passed, update the timezone.
- If `--clear=true` is passed, set the timezone to Java null so the system uses the default configuration.
- If both `--zone` and `--clear=true` are passed together, report a conflict error.

Try these commands:

~~~text
settings set-timezone
settings set-timezone --zone=""
settings set-timezone --zone=Asia/Ho_Chi_Minh
settings set-timezone --clear=true
settings set-timezone --zone=UTC --clear=true
~~~

After completing, verify:

1. Does the command detect whether the option appeared or not?
2. Is an empty string distinguished from null?
3. Does the text `null` remain an ordinary string?
4. Is the default value applied only when the user omits the option?
5. Does the clear command explicitly produce Java null?

## References

- [Spring Shell – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell – Command Context](https://docs.spring.io/spring-shell/reference/commands/context.html)
- [Spring Shell API – CommandContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html)
- [Spring Shell API – CommandOption](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html)
- [Spring Shell API – @Option](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Option.html)
- [Spring Shell – Option Validation](https://docs.spring.io/spring-shell/reference/commands/validation.html)
- [Spring Shell issue #1273 – Null default for omitted String options](https://github.com/spring-projects/spring-shell/issues/1273)
- [Spring Shell issue #1262 – Default values for primitive options](https://github.com/spring-projects/spring-shell/issues/1262)
- [Spring Shell – v4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
