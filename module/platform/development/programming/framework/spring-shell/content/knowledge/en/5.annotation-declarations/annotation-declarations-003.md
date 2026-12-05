# The `@Command` and `@Option` Model in Spring Shell 3.x

Spring Shell 3.x provides a new annotation model for turning Java methods into command-line application commands. `@Command` defines the command and how its name is structured; `@Option` describes the named parameters users pass when invoking the command. Combined with the Spring component model, these two annotations keep CLI code concise, readable, and capable of generating help output directly from declared metadata.

In the `SPRING_SHELL` module, this model serves as the foundation for declaring commands, handling arguments, validating input data, providing help, and enabling autocompletion. This lesson focuses on the `org.springframework.shell.command.annotation` API in Spring Shell 3.x. It is distinct from the legacy `@ShellComponent`, `@ShellMethod`, and `@ShellOption` annotations, and also differs in package names and attributes from the Spring Shell 4.x API.

## 1. Roles of `@Command` and `@Option`

A command typically has three parts: the action name, a description for the user, and input values. In Spring Shell 3.x's annotation model, these parts are declared as follows:

| Annotation | Usage Location | Role |
| --- | --- | --- |
| `@Command` | On a class or method | Marks a command target, sets the command name, description, group, and related metadata |
| `@Option` | On a method parameter | Defines long/short option names, default value, required status, and description |
| `@Argument` | On a method parameter | Defines a positional parameter on the command line |

Example command for creating a user:

```text
user create --username linh --role editor
```

Here `user create` is the command path; `--username` and `--role` are options. Spring Shell resolves the command name first, then binds option values to the corresponding method parameters.

## 2. Registering Command Targets in the Application

A class annotated with `@Command` needs to be managed by Spring as a bean. At the same time, the application must enable command target registration. In Spring Boot, the common approach is to place `@CommandScan` on the application class to scan commands in that class's package and its subpackages.

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.shell.command.annotation.CommandScan;

@SpringBootApplication
@CommandScan
public class CliApplication {

    public static void main(String[] args) {
        SpringApplication.run(CliApplication.class, args);
    }
}
```

If you want to specify command classes explicitly instead of scanning packages, you can use `@EnableCommand` on a configuration class:

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.annotation.EnableCommand;

@Configuration
@EnableCommand(UserCommands.class)
public class ShellCommandConfiguration {
}
```

`@Command` marks a class or method as a command candidate; the annotation alone does not automatically register every command class into the application. `@CommandScan` or `@EnableCommand` determines which command targets enter the registry. If you forget the registration step, the application can still start, but the command will not appear in help and cannot be invoked from the shell.

## 3. Declaring Commands with `@Command`

`@Command` can be placed on a method to define a standalone command. The `command` attribute takes the command name; `description` provides a short description; `group` clusters related commands in help output.

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
public class SystemCommands {

    @Command(
        command = "status",
        description = "Display the application status.",
        group = "System"
    )
    public String status() {
        return "Application is running";
    }
}
```

Once registered, the user invokes the command:

```text
shell:> status
Application is running
```

If the method returns a value, Spring Shell sends that value to the shell output. The example above returns a `String` for the shell to display. For commands that need multi-line output or complex formatting, use return types and output mechanisms suited to your application design.

### Setting a Shared Prefix at the Class Level

The `@Command` annotation can also be placed on a class to declare a shared prefix and default metadata for the command methods inside. When the class has `@Command(command = "user")` and a method has `@Command(command = "create")`, the full command path is `user create`.

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
@Command(command = "user", group = "User Management")
public class UserCommands {

    @Command(command = "create", description = "Create a new user.")
    public String create() {
        return "User created";
    }

    @Command(command = "list", description = "List users.")
    public String list() {
        return "User list";
    }
}
```

The user invokes both commands:

```text
shell:> user create
User created

shell:> user list
User list
```

A class-level declaration can also supply `group`, `description`, `hidden`, `alias`, and `interactionMode` as shared metadata. Values placed at the method level can override the corresponding metadata when the API supports inheriting that attribute. This allows a class to group commands by business domain without repeating the same configuration on every method.

## 4. Declaring Options with `@Option`

`@Option` is placed directly on a method parameter. Commonly used attributes include:

| Attribute | Type | Meaning |
| --- | --- | --- |
| `longNames` | `String[]` | Long option names, typically invoked with the `--` prefix; the first element is the primary name and subsequent elements are aliases |
| `shortNames` | `char[]` | Short option names, typically invoked with a single hyphen; the first element is the primary name |
| `required` | `boolean` | Marks the option as required; defaults to `false` |
| `defaultValue` | `String` | Default value when the user omits the option |
| `description` | `String` | Option description in help output |
| `label` | `String` | Suggested label for the option value in help output |
| `arity`, `arityMin`, `arityMax` | Enum or `int` | Controls the number of values an option can accept |

Example:

```java
@Command(command = "create", description = "Create a new user.")
public String create(
        @Option(
            longNames = {"username", "user"},
            shortNames = 'u',
            required = true,
            description = "Username"
        ) String username,
        @Option(
            longNames = "role",
            shortNames = 'r',
            defaultValue = "viewer",
            description = "User role"
        ) String role) {
    return "Created " + username + " with role " + role;
}
```

With the command above, the following invocations are semantically equivalent:

```text
create --username linh --role editor
create --user linh --role editor
create -u linh -r editor
create --username linh
```

The last command omits `--role`, so the method receives the default value `viewer`. The `username` option is required; if omitted, the shell reports an input parsing error and does not invoke the command with an assumed valid username.

Long option names do not need hyphens inside the annotation value. For example, `longNames = "username"` creates `--username`; `shortNames = 'u'` creates `-u`. If multiple names are declared, the first element is the primary name and the remaining elements are aliases.

## 5. Combining `@Command` and `@Option` in a Complete Example

The following example organizes commands under the `user` group, using a required option, an option with a default value, and a boolean option. The class is annotated with `@Validated` so Bean Validation constraints on parameters can be enforced when method validation is configured in the application.

```java
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Positive;

import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;
import org.springframework.validation.annotation.Validated;

@Component
@Validated
@Command(command = "user", group = "User Management")
public class UserCommands {

    @Command(command = "create", description = "Create a new user.")
    public String create(
            @Option(
                longNames = "username",
                shortNames = 'u',
                required = true,
                description = "Username"
            ) @NotBlank String username,
            @Option(
                longNames = "role",
                shortNames = 'r',
                defaultValue = "viewer",
                description = "User role"
            ) String role,
            @Option(
                longNames = "enabled",
                defaultValue = "false",
                description = "Mark account as enabled"
            ) boolean enabled) {

        return "username=" + username
                + ", role=" + role
                + ", enabled=" + enabled;
    }

    @Command(command = "find", description = "Find user by ID.")
    public String find(
            @Option(
                longNames = "id",
                shortNames = 'i',
                required = true,
                description = "User ID"
            ) @Positive long id) {

        return "Finding user with ID " + id;
    }
}
```

Example invocations:

```text
shell:> user create --username linh --role editor --enabled
username=linh, role=editor, enabled=true

shell:> user create -u minh
username=minh, role=viewer, enabled=false

shell:> user find --id 42
Finding user with ID 42
```

Class-level `@Command(command = "user")` sets the prefix for both methods. `@Command(command = "create")` and `@Command(command = "find")` define the final segment of the path. `@Option` maps each option to its corresponding parameter; `@NotBlank` and `@Positive` express data-level validity rules.

To use Jakarta Validation constraints in a Spring Boot application, a Bean Validation implementation must be on the classpath, usually added via the `spring-boot-starter-validation` dependency. `@Validated` enables Spring method validation on the bean. Constraints catch invalid input before business logic proceeds; error messages should be clear enough for users to know which option to fix.

A boolean option can act as a flag. When the user passes `--enabled` alone, the boolean value becomes true; if omitted, `defaultValue = "false"` is used. For other parameter types, options normally require an accompanying value, such as `--username linh` or `--id 42`.

## 6. `@Option` and Positional Parameters

Named options and positional arguments serve two different syntax styles:

- Named options are identified by `longNames` or `shortNames`, such as `--id 42` or `-i 42`.
- Arguments are identified by position on the command line, such as `user show 42`.

In the 3.x annotation model, positional parameters can be declared with `@Argument`. When a command has multiple parameters, named options are usually easier to read and less order-dependent. Arguments suit short, natural values with a fixed order, such as a file name or an entity ID.

```java
import org.springframework.shell.command.annotation.Argument;
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;

@Command(command = "show")
public String show(
        @Argument(index = 0, description = "User ID") long id,
        @Option(longNames = "details", defaultValue = "false") boolean details) {
    return details ? "User details " + id : "User " + id;
}
```

Calling `show 42 --details` passes `42` into the first positional argument and enables the `details` option. Avoid using `@Option` to describe a positional value, or using `@Argument` when the syntax calls for an explicit option name.

## 7. Default Values, Requiredness, and Data Types

`required` and `defaultValue` address two different needs. `required = true` requires the user to pass the option; `defaultValue` supplies a fallback value when the option is omitted. When an option is optional and has no default value, the parameter's data type affects how the missing state is represented.

| Declaration | Behavior When Omitting the Option |
| --- | --- |
| `@Option(required = true) String name` | The shell requires the user to supply a value |
| `@Option(defaultValue = "viewer") String role` | The parameter receives the string `viewer` |
| `@Option String note` | The parameter may have no value; use a reference type if you need to represent `null` |
| `@Option(defaultValue = "false") boolean enabled` | The parameter receives `false` |

The value of `defaultValue` is declared as a string and converted to the parameter type. Thus, `defaultValue = "42"` can be used for a numeric parameter; the default value must be convertible to the declared type.

Spring Shell supports basic types such as `String`, booleans, numbers, enums, and arrays. When using an enum, the input value must match one of the declared enum constants. For lists or multiple values, define arity clearly so users know whether an option accepts one or multiple values. If the "not passed" state differs from `false`, consider using `Boolean` instead of `boolean` so a missing value can be distinguished from false.

## 8. Command Metadata and Help

`@Command` does more than register a command name. Its metadata also helps the shell organize the command list and describe usage:

- `description`: short description shown in the command listing.
- `group`: groups commands by functionality in help.
- `alias`: declares alternative names for the command.
- `hidden`: hides the command from standard help output when keeping an internal operation.
- `interactionMode`: indicates which interaction mode the command suits, such as interactive sessions only or non-interactive mode.

`@Option(description = "...")` adds a description for each input value. Write descriptions that explain the option's purpose, units, or expected value format. Well-chosen option names paired with clear descriptions help users understand a command through `help` without reading source code.

Example of a command with an alias and complete descriptions:

```java
@Command(
    command = "list",
    alias = "ls",
    description = "List users.",
    group = "User Management"
)
public String list(
        @Option(longNames = "active-only", description = "Show only active accounts")
        boolean activeOnly) {
    return activeOnly ? "Active accounts list" : "All users";
}
```

If this method resides in a class prefixed with `@Command(command = "user")`, users invoke the primary command via `user list` and the alias via `user ls`. Test `help` after registration to confirm the name, alias, group, and description appear as expected.

## 9. Common Errors

| Symptom | Common Cause | Fix |
| --- | --- | --- |
| Command does not appear in `help` | The class is not a Spring bean or not registered via `@CommandScan`/`@EnableCommand` | Check component scanning and command target registration configuration |
| Command has the wrong name | Class-level prefix combined with method command incorrectly | Check `command` at both the class level and method level |
| `--username` is not recognized | `longNames` does not match the option name entered by the user | Use the exact declared name; remember `longNames` does not include the `--` prefix |
| `-u` does not work | `shortNames = 'u'` was not declared or wrong character entered | Check the short name and invoke with `-u` |
| Command still runs when option is missing | Option was not marked `required = true` | Mark it required or set a default appropriate for business logic |
| Default value fails to convert | `defaultValue` is incompatible with the parameter type | Fix the default value or the parameter data type |
| Constraint is not applied | Missing validation provider or method validation not enabled on the bean | Add a Bean Validation implementation and configure `@Validated` properly |
| Command is grouped incorrectly in help | `group` is missing or overridden at the method level | Check metadata on both the class and the method |

When testing a command, cover at least these cases: calling with all valid options; omitting a required option; omitting an option with a default value; passing a wrong-type value; passing a value that violates a constraint; and invoking via alias or short name. These cases verify both command resolution and parameter binding and validation.

## 10. Compatibility Notes Across Spring Shell Generations

In Spring Shell 3.x, you may encounter two annotation models in projects:

| Model | Representative Annotations | Characteristics |
| --- | --- | --- |
| New annotations | `@Command`, `@Option`, `@Argument` in `org.springframework.shell.command.annotation` | Allows `@Command` at the class level for prefixes; uses `longNames` and `shortNames` for options |
| Legacy annotations | `@ShellComponent`, `@ShellMethod`, `@ShellOption` in `org.springframework.shell.standard` | Older model with `key`, `value`, and its own option declaration style |

Do not mix legacy annotations and new annotations in the same command class unless performing an intentional migration. When reading examples online, verify the documentation version because Spring Shell 4.x further changes packages and attribute names; for example, 4.x may use `name`, `longName`, and `shortName` instead of 3.x's `command`, `longNames`, and `shortNames` API.

## 11. Command Declaration Checklist

- The command class is a Spring bean and is registered via `@CommandScan` or `@EnableCommand`.
- Class-level and method-level `@Command` combine into the intended command path.
- Every command has a concise description and an appropriate group so help is easy to read.
- `@Option` uses the right `longNames` and `shortNames`; aliases do not collide.
- Required options, optional options, and default values accurately reflect business requirements.
- Parameter types and `defaultValue` are compatible; constraints are enabled where needed.
- Commands are tested with valid inputs, missing options, wrong types, and invalid constraints.
- Examples and usage instructions match the project's exact Spring Shell 3.x version.

## References

- [Spring Shell 3.2 — Annotation-Based Command Registration](https://docs.spring.io/spring-shell/reference/3.2/commands/registration/annotation.html)
- [Spring Shell 3.4 — `@Command` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Command.html)
- [Spring Shell 3.4 — `@Option` API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Option.html)
- [Spring Shell 3.4 — Short Option Format](https://docs.spring.io/spring-shell/reference/3.4/options/short.html)
- [Spring Shell 3.4 — Default Option Value](https://docs.spring.io/spring-shell/reference/3.4/options/default.html)
- [Spring Shell 3.4 — Optional Option Value](https://docs.spring.io/spring-shell/reference/3.4/options/optional.html)
