# Multi-Word Commands, Prefixes, and Subcommand Structure

When a CLI has many features, placing every command into a flat list of unrelated names makes commands hard to discover and syntax hard to remember. Spring Shell lets you organize command names into multiple words, share a common prefix across a group of operations, and cluster related commands in help output. For example, instead of creating loosely related names like `create-user`, `delete-user`, and `list-users`, an application can offer a consistent command family: `user create`, `user delete`, and `user list`.

In the `SPRING_SHELL` module, command structure directly affects command discoverability, argument handling, validation, help, and completion. A clear command tree also keeps scripts and pipelines calling the CLI stable as the application adds features.

## 1. Concepts to distinguish

A command can be described as a path of one or more parts. For instance, `user create` has two parts: `user` is the prefix, and `create` is the action. From the user's perspective, these parts form a hierarchical structure.

| Concept | Meaning | Example |
| --- | --- | --- |
| Multi-word command | A command name containing two or more parts | `user create` |
| Prefix | A shared leading token placed before multiple commands to set context | `user` in `user create` and `user list` |
| Subcommand | A command located under a shared prefix or command path | `create`, `list`, `delete` under `user` |
| Command group | A label that groups related commands in `help` output | `User Management` |
| Alias | An alternative name for invoking the same command | `users` invoking `user list` if declared |

Prefixes and command groups serve different purposes. A prefix is part of the syntax users must type; a command group only affects how commands are presented in `help`. Placing two commands into the same `User Management` group does not automatically create a `user` prefix.

Example of a command tree:

```mermaid
flowchart TD
    A[CLI] --> B[user]
    A --> C[project]
    B --> D[create]
    B --> E[list]
    B --> F[delete]
    C --> G[build]
    C --> H[deploy]
```

Users can read this structure as operations on each resource type:

```text
user create --username linh
user list --active true
user delete --id 42

project build --name storefront
project deploy --environment staging
```

## 2. Choose how to organize command names

Not every CLI needs a deep command tree. Choose a structure based on the number of operations, domain relationships, and how users look up commands.

### Flat command names

For small applications, single command names can be clear enough:

```text
version
health
config-show
```

This approach is easy to declare and invoke. As the number of commands grows, flat names can become long and inconsistent because each team picks its own convention.

### Multi-word command names

When multiple operations act on the same resource type, use a noun as the prefix and a verb as the action:

```text
user create
user list
user disable
user delete
```

Users only need to remember the word `user` to find related operations. The following words describe the specific action.

### Multi-level command trees

A command path can contain multiple parts when the domain genuinely has multiple levels:

```text
project environment create
project environment list
project environment delete
```

Only add another level when it clarifies the relationship between operations. A tree that is too deep forces users to remember many words before reaching options; in many cases, two levels are enough.

### Use aliases for frequent operations

Aliases shorten a long command or preserve familiar syntax:

```text
user list
users
```

Both invocations can execute the same operation if `users` is registered as an alias. An alias must be memorable and must not collide with another command. Avoid creating too many aliases because they increase the number of syntaxes to document and test.

## 3. Declare multi-word commands in Spring Shell 3.x

In the new annotation model of Spring Shell 3.x, `@Command` can be placed on both classes and methods. The `command` attribute specifies the command name; when declared at the class level, that value becomes a prefix for method-level commands.

```java
import org.springframework.shell.command.annotation.Command;
import org.springframework.shell.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
@Command(command = "user", group = "User Management")
public class UserCommands {

    @Command(command = "create", description = "Create a new user.")
    public String create(
            @Option(longNames = "username") String username) {
        return "Created user " + username;
    }

    @Command(command = "list", description = "List users.")
    public String list() {
        return "User list";
    }

    @Command(command = "delete", description = "Delete a user by ID.")
    public String delete(@Option(longNames = "id") long id) {
        return "Requested deletion for user " + id;
    }
}
```

The class-level prefix combines with the method-level name. Users invoke `user create`, `user list`, and `user delete`. The `User Management` group gathers them together in help. If one method needs to appear in a different group, you can declare `group` at the method level to override the inherited group.

If you do not want a class-level prefix, you can declare the full path on each method:

```java
@Command(command = "user create", description = "Create a new user.")
public String create() {
    return "Created user";
}

@Command(command = "user list", description = "List users.")
public String list() {
    return "User list";
}
```

This explicit declaration is useful when a class contains commands belonging to different branches or when you want to avoid relying on a class-level prefix.

In the legacy API of Spring Shell 3.x, multi-word names can be registered with `@ShellMethod(key = "user create")`. `@ShellCommandGroup` or the `group` attribute of `@ShellMethod` specifies the display group in help. That is the older model; do not mix `@ShellMethod` and `@Command` in the same example unless you intentionally maintain two separate APIs.

## 4. Declare prefixes and groups in Spring Shell 4.x

Spring Shell 4.x changes how annotations are organized. `@Command` is placed only on methods and uses the `name` attribute. Starting in Spring Shell 4.0.2, `@CommandGroup` provides a shared prefix and group name for commands in a class.

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Option;

@CommandGroup(
    prefix = "user",
    name = "User Management",
    description = "User management operations"
)
public class UserCommands {

    @Command(name = "create", description = "Create a new user.")
    public String create(
            @Option(longName = "username", required = true) String username) {
        return "Created user " + username;
    }

    @Command(name = "list", description = "List users.")
    public String list() {
        return "User list";
    }

    @Command(name = "delete", description = "Delete a user by ID.")
    public String delete(@Option(longName = "id", required = true) long id) {
        return "Requested deletion for user " + id;
    }
}
```

These methods are invoked as `user create`, `user list`, and `user delete`. `@CommandGroup` also provides the `User Management` group name for help. This annotation is a Spring component stereotype, so the class is registered as a bean when within component scan scope.

If the project uses Spring Shell 4.0.0 or 4.0.1, `@CommandGroup` is not yet available. Declare the full path on each method, such as `@Command(name = {"user", "create"})`, or upgrade to version 4.0.2 or later where `@CommandGroup` is supported.

For Spring Shell 3.x, do not copy the 4.x `name` and `@CommandGroup` syntax into 3.x code: the new 3.x API uses `command` and allows `@Command` on classes. Conversely, once migrated to 4.x, do not retain class-level `@Command(command = ...)`.

## 5. Help groups are not prefixes

A help group can contain commands with different prefixes, and a prefix can be used for commands across the same group. These two mechanisms solve two different needs:

```java
@Command(name = "user list", group = "Administration")
public String listUsers() {
    return "User list";
}

@Command(name = "project list", group = "Administration")
public String listProjects() {
    return "Project list";
}

@Command(name = "system status", group = "Diagnostics")
public String status() {
    return "System is running";
}
```

In this example, `Administration` gathers two commands under two different prefixes; `Diagnostics` contains the `system status` command. When users type a command, they still enter the path such as `user list` or `system status`. Group names do not participate in command resolution.

In Spring Shell 3.x, `group` can be set on class-level or method-level `@Command`; method-level `group` takes higher precedence. In Spring Shell 4.x, `group` can be set directly on `@Command` or via `@CommandGroup` for the whole class. Choose a consistent grouping rule so `help` does not turn into a confusing list.

## 6. How Spring Shell resolves command paths

Spring Shell identifies the command name and subparts before binding options and arguments. The general syntax can be pictured as:

```text
CommandName [SubCommandName ...] [Option | Argument ...]
```

For example:

```text
user create --username=linh --role editor
```

is split into the following parts:

| Part | Value | Role |
| --- | --- | --- |
| Command path | `user create` | Identifies the command to invoke |
| Long option | `--username=linh` | Passes the username |
| Long option | `--role editor` | Passes the role |

Spring Shell's parser supports options in `--key=value` or `--key value` form, and short form `-k=value` or `-k value`. Options and arguments can appear in any order supported by the parser. When subcommands exist, prefer named options instead of multiple positional arguments to avoid confusing path tokens with data.

Values containing spaces need to be enclosed in quotes:

```text
user create --display-name "Nguyen Van Linh"
```

Quotes instruct the parser to treat the entire phrase as one value. If a command is invoked from a script, also check the OS shell's quoting rules because quotes may be processed before the string reaches Spring Shell.

## 7. Design command branches to avoid conflicts

A good command tree has unique paths, predictable names, and avoids hard-to-resolve ambiguities. Apply these principles:

- Use nouns as prefixes and verbs as actions: `user create`, `user disable`, `user list`.
- Keep depth reasonable. Only add `project environment` if environment is truly a sub-concept with its own distinct operations.
- Do not register two commands with the same path; aliases must also be unique within the command registry.
- Avoid letting a token serve as both a subcommand and the first positional argument.
- Prefer named options when a command has multiple parameters or subcommands.
- Place commands that need to share state or collaborators into the same class when doing so simplifies the design; split classes when feature groups have distinct responsibilities.

### Note on parent commands and deeper subcommands

The Spring Shell 3.4 technical documentation explicitly notes a limitation in the registration model: registering both a command as an explicit parent and a deeper subcommand beneath that same parent is not supported simultaneously. For example, you cannot register both `project environment` as an executable command and `project environment create` as a subcommand in this way.

If both operations are needed, redesign the path to avoid conflicts, for example:

```text
project environment-show
project environment create
project environment list
```

Or use a separately named root command and place subcommands under another branch. For versions other than 3.4, confirm the corresponding limitation in the documentation/API of that exact version before relying on that structure.

## 8. Organize command classes by domain

Putting every command in one giant class makes the class hard to read and pulls unrelated dependencies together. Conversely, creating one class per small command can fragment configuration and component scanning.

A balanced approach is organizing classes by domain:

```text
commands/
  UserCommands.java
  ProjectCommands.java
  EnvironmentCommands.java
  SystemCommands.java
```

Each class holds operations for the same resource and shares the required collaborators. For instance, `UserCommands` can depend on `UserService`; `ProjectCommands` depends on `ProjectService`. Business logic stays in services so it can be invoked from web APIs, batch jobs, or tests without going through the shell.

Do not store important business state in mutable fields of a command class just because methods in the same class can access that field. Command beans are typically managed in the application context; if session state is needed, use a dedicated component with clear lifecycle and synchronization rules.

## 9. Verify the command tree and help

After declaring commands, verify both invocation and display. A command might run properly yet be grouped under the wrong heading in `help`; conversely, a command might appear in help while the invocation path behaves unexpectedly because the prefix was assembled incorrectly.

Verification checklist:

1. Invoke every command by its full path, including both prefixes and subparts.
2. Test aliases if present; verify each alias invokes the exact right command and does not shadow another command name.
3. Run `help` to check groups, descriptions, and displayed syntax.
4. Test commands with no options, missing required options, and invalid option types.
5. Test values with spaces and invoke the same command from a script.
6. Test nonexistent subcommands and incomplete paths to confirm error messages are clear.
7. Check auto-completion if the application enables completion for commands and options.

| Symptom | Possible cause | How to resolve |
| --- | --- | --- |
| `user create` is not recognized | Prefix or subcommand name does not match configuration | Check `command` in 3.x or `name`/`prefix` in 4.x |
| Command appears in the wrong group in `help` | Method-level group overrides class-level group or group was not set | Check metadata precedence rules for your version |
| Typing `user` makes the shell report command not found | Only subcommand `user create` exists, with no standalone `user` command | Invoke the subcommand or register a root command if a standalone action is needed |
| Alias invokes the wrong command | Alias conflicts or is too similar to another name | Choose a unique alias, document it, and test |
| Multi-level path is ambiguous | A parent command and subcommand share a path segment in an unsupported model | Redesign command names and verify version limitations |

## 10. Command structure design checklist

- Command names clearly express the resource and action.
- Prefixes are used consistently across operations in the same domain.
- Help groups are used to organize display and are not confused with invocation syntax.
- Command depth is appropriate; paths do not collide and aliases are unambiguous.
- Named options are preferred when commands have multiple parameters or subcommands.
- Annotation structure matches the Spring Shell version in use.
- Help, completion, scripts, and user documentation reflect the exact same command paths.
- The command tree has been tested with both valid cases and invalid paths.

## References

- [Spring Shell 3.4 — Command Annotation API](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/annotation/Command.html)
- [Spring Shell 3.4 — Command Registration](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/registration.html)
- [Spring Shell 3.4 — Organizing Commands](https://docs.spring.io/spring-shell/reference/3.4/commands/organize.html)
- [Spring Shell 4.x — Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [Spring Shell 4.x — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
