# Resolving Multi-Word Commands and Subcommands

When a CLI offers many features, single-word command names like `create`, `delete`, or `list` quickly become hard to manage because they do not indicate which entity is being acted upon. Spring Shell allows organizing commands into multi-word names such as `user create`, `user delete`, and `user list`. With the modern command API, you can also declare a prefix at the class level and define subcommands at the method level.

In the `SPRING_SHELL` module, this organization supports building discoverable commands, consistent argument handling and validation, help and auto-completion, while keeping the CLI suitable both interactively and when invoked from scripts or automated programs.

## 1. Distinguishing Multi-Word Commands and Subcommands

These two concepts are related but not identical:

- **Multi-word command:** a single command registered under a name containing multiple words, for example `user create`. In the `@ShellMethod` API, this entire string is a single command key.
- **Subcommand:** a command nested under a shared prefix in the command hierarchy, for example `user` is the branch and `create`, `delete`, `list` are the operations underneath it. The modern `@Command` API supports declaring the prefix at the class level and subcommand names at the method level.

For CLI users, both approaches produce readable syntax:

```text
user create --username linh --role editor
user list --active true
user delete --id 42
```

The word `user` indicates the target resource group, while the next word describes the operation. These words are part of the command path; they are not arguments to the handler method.

```mermaid
flowchart TD
    A[user] --> B[create]
    A --> C[list]
    A --> D[delete]
    B --> E[--username, --role]
    C --> F[--active]
    D --> G[--id]
```

## 2. Registering Multi-Word Commands with `@ShellMethod`

In the standard annotation API, commonly used in Spring Shell 2.x projects and still present as a legacy API in Spring Shell 3.x, `@ShellComponent` marks the bean containing commands and `@ShellMethod` registers each method. The `key` attribute sets the command name. The value of `key` may contain spaces, and multiple keys can be declared to create aliases for the same method.

The following example registers three user management commands:

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
public class UserCommands {

    @ShellMethod(key = "user create", value = "Create a new user.")
    public String create(
            @ShellOption("--username") String username,
            @ShellOption(value = "--role", defaultValue = "viewer") String role) {
        return "Created user " + username + " with role " + role;
    }

    @ShellMethod(key = {"user list", "users"}, value = "List users.")
    public String list() {
        return "User list";
    }

    @ShellMethod(key = "user delete", value = "Delete a user by ID.")
    public String delete(@ShellOption("--id") long id) {
        return "Requested deletion of user with ID " + id;
    }
}
```

Corresponding invocations:

```text
shell:> user create --username linh --role editor
Created user linh with role editor

shell:> user create --username minh
Created user minh with role viewer

shell:> user list
User list

shell:> users
User list

shell:> user delete --id 42
Requested deletion of user with ID 42
```

In this example, `user create`, `user list`, and `user delete` are three independently registered commands. The alias `users` invokes the same method as `user list`. The word `user` does not automatically become an executable command on its own; if you want users to invoke `user` directly, you must register an additional command with that key.

You should follow a single naming convention across the entire CLI. For instance, if you choose the `user create` form, use `user list` and `user delete` consistently instead of mixing styles such as `create-user`, `user-remove`, or `deleteUser` unless there is a specific compatibility reason.

## 3. Declaring Branches and Subcommands with the `@Command` API

The modern command API provides a cleaner way to declare hierarchy. You can place `@Command(command = "user")` on the class to define a shared prefix; methods inside declare the subcommand part such as `create`, `list`, or `delete`. Spring Shell combines the class-level prefix with the method-level name to form the full command path.

Example using the `@Command` API:

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
@Command(command = "user")
public class UserCommands {

    @Command(command = "create", description = "Create a new user.")
    public String create(
            @Option(longName = "username") String username,
            @Option(longName = "role", defaultValue = "viewer") String role) {
        return "Created user " + username + " with role " + role;
    }

    @Command(command = "list", description = "List users.")
    public String list() {
        return "User list";
    }

    @Command(command = "delete", description = "Delete a user by ID.")
    public String delete(@Option(longName = "id") long id) {
        return "Requested deletion of user with ID " + id;
    }
}
```

With Spring Boot and Spring Shell's auto-configuration, command targets are discovered according to the application's configuration. If you use a non-Spring Boot application, you must declare command targets via the corresponding registration mechanism, such as `@EnableCommand` on the application configuration.

Users invoke the prefixed commands as follows:

```text
shell:> user create --username linh --role editor
shell:> user list
shell:> user delete --id 42
```

The annotation attribute names differ between the two models: the standard API uses `@ShellMethod(key = ...)` and `@ShellOption(...)`; the newer API uses `@Command(command = ...)` and `@Option(...)`. When implementing, pick the model supported by your project's Spring Shell version and use its corresponding annotations consistently. Do not mix annotations from both models in the same example assuming they are directly interchangeable.

## 4. How Does Spring Shell Resolve a Command Line?

When receiving a command line, the shell must determine which part is the command path, which part is options, and which part is arguments. With the modern command syntax, the general structure looks like this:

```text
CommandName [SubCommandName ...] [Option | Argument ...]
```

Example:

```text
user create --username linh --role editor
```

is interpreted in parts:

| Component | Value in example | Meaning |
| --- | --- | --- |
| Command name | `user` | Prefix or root command |
| Subcommand name | `create` | Operation to execute under the `user` prefix |
| Option | `--username linh` | Named parameter bound to the command method |
| Option | `--role editor` | Another named parameter of the same command |

The high-level processing flow consists of these steps:

1. **Tokenization:** the shell splits the input line into tokens based on whitespace and quoting rules.
2. **Path recognition:** the shell matches the leading tokens against registered commands to identify the corresponding command or subbranch.
3. **Parameter parsing:** the remaining tokens are classified into named options or positional arguments.
4. **Conversion and validation:** text values are converted to the method parameter types; validation constraints are applied if declared.
5. **Command invocation:** the handler method is executed with the bound values.
6. **Return result:** the return value or error is passed to the shell's output and error-handling mechanism.

If the path does not match any registered command, the shell cannot invoke the intended method. If the command is recognized but a required option is missing or a value cannot be converted, the error occurs during parameter binding or validation.

## 5. Options, Arguments, and Values with Spaces

Options are named parameters, typically prefixed with `--`; arguments are positional parameters. When a command has multiple levels, prefer named options for important values so calls remain readable and avoid ordering mistakes.

In the modern command API, long options can be written in two forms:

```text
user create --username linh --role editor
user create --username=linh --role=editor
```

Values containing spaces must be enclosed in quotes so the shell treats the whole phrase as a single value:

```text
user create --username "Nguyen Van Linh" --role editor
user create --username="Nguyen Van Linh" --role=editor
```

Spring Shell supports single and double quotes for values containing spaces. Outer quotes are stripped when binding the value. If a value needs to contain the same quote character used to enclose it, escape that character according to parser rules. A string whose quotes are not properly closed will be rejected during parsing.

Example of a command with a positional argument:

```text
user rename 42 --display-name "Linh Nguyen"
```

Here `42` is the identifier argument, while `--display-name` is an option. When there are multiple arguments, their order must match the command's parameter indices or declarations. For subcommands with many parameters, named options are usually easier to read and less ambiguous than purely positional arguments.

Note: in the Spring Shell 4 parser, every option is expected to have a value, including boolean options; flag-only syntax such as `--force` is not equivalent to passing `true` under this rule. Check the option syntax and boolean representation for the version you are using.

## 6. Command Prefixes Differ from Help Display Groups

When organizing many commands, distinguish between two purposes:

- **Prefix:** part of the command invocation path. For example, `user` + `create` forms `user create`.
- **Group:** used to cluster related commands on the help screen. A group name does not automatically become a word users must type when invoking the command.

In the modern `@Command` API, declaring `@Command(command = "user")` at the class level creates the prefix for subcommand methods. The `group` attribute specifies the display group. For example, `user create` and `user delete` can both belong to the `User Management` group in help while keeping the same invocation path.

With the standard API, `@ShellMethod` has a `group` attribute to categorize commands in the help listing. Assigning the same group to `user create` and `user delete` does not automatically create a `user` prefix; if you want users to type two words, include both words in `key`.

Clearly distinguishing these two concepts prevents a common design mistake: seeing commands grouped together in `help` and assuming that group name is also an invokable command branch from the terminal.

## 7. Avoiding Conflicts and Ambiguity When Designing the Command Tree

An easy-to-use command structure requires consistent conventions and paths clear enough for users to recognize each action. When adding a new command, review the following points:

- Do not register two different methods under the same command key or the same command path.
- Avoid aliases that are too short or collide with command names that have a different meaning.
- Use nouns as prefixes and verbs as subcommands, for example `user create`, `user disable`, `user list`.
- Keep naming consistent across interactive commands, user guides, and automated scripts.
- Do not use an argument value as a hierarchical keyword if it could be confused with a subcommand name.
- When there are multiple command levels, use named options for important values and describe them clearly in help.

For example, if you have both `user show` and `user show history`, consider whether both operations truly need the same prefix or if a clearer name like `user history` works better. If a word can be interpreted either as a subcommand name or as the first argument, users will struggle to predict which way the shell interprets it; design the syntax to eliminate that ambiguity.

## 8. Troubleshooting and Resolving Resolution Errors

When a command does not run as expected, inspect in resolution order:

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| `user create` is not recognized | Command is not registered, wrong prefix, or wrong subcommand name | Check command bean, registration annotations, and spelling of the full path |
| `user` runs without a matching operation | The prefix is only a branch and no standalone handler is registered for `user` | Invoke a registered subcommand or register a root command if business logic needs it |
| Command is matched but reports missing parameter | Missing required option or positional argument | Compare against the method signature and command help |
| Value with spaces is split into multiple parts | Value is not enclosed in quotes | Wrap the entire value in single or double quotes |
| Value cannot be converted | Value does not match the parameter type, e.g., non-numeric string passed to `long` | Check data type, converters, and input content |
| Command appears in the wrong group in `help` | The group attribute was not declared or was overridden at the method level | Check `group` at both class and command levels |

Test commands from the terminal in all three scenarios: entering the valid path and parameters; omitting a parameter; and entering an incorrect subcommand name. For commands with string options, also test values containing spaces and quote characters. If the CLI is invoked from a script, test using the exact syntax from the script to catch differences caused by how the outer shell processes quotes.

## 9. Multi-Level Command Design Checklist

- Command paths clearly express the entity and action, e.g., `user create`.
- Each path is uniquely registered; aliases do not introduce conflicts.
- Command prefixes and help display groups are configured for their proper purposes.
- Options and arguments have clear names, types, default values, and validation.
- Values containing spaces are properly quoted.
- Help describes the full syntax and provides subcommand invocation examples.
- Invalid paths, missing parameters, and invalid data types have been tested.

## References

- [Spring Shell — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell — Legacy Annotation](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html)
- [Spring Shell — Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [Spring Shell — `@Command` API](https://docs.spring.io/spring-shell/docs/current/api/org/springframework/shell/command/annotation/Command.html)
