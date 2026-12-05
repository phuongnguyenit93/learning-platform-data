# Distinguishing Help Groups from the Executable Command Tree

When a CLI has many features, users need both to locate commands in help output and to know the exact syntax to invoke them. Spring Shell supports two related but independent concepts: **display groups in help** and **the command path executed by the parser**.

Display groups gather commands with a shared purpose under a label such as `User Management` or `Reporting`. A command path defines the sequence of tokens the user types, such as `user list` or `report export`. Renaming a group does not automatically change the command path; adding a prefix to a path does not determine its group label in help either.

This article uses the Spring Shell 4.x API model. This is an important point when upgrading from 3.x, because Spring Shell 4 moves class-level command grouping to the `@CommandGroup` annotation and restricts `@Command` to methods only.

## 1. Two structures serving two purposes

Consider an admin application with user operations:

```text
user list
user show 42
user disable 42
```

All three commands share one domain. In help output, they can be presented under the `User Management` group. However, `User Management` is not part of the syntax users type. Users invoke `user list`, not `User Management list`.

| Concept | Answers the question | Example |
|---|---|---|
| Group (help group) | Which functional group is this command placed with when displayed? | `User Management` |
| Command name/path | Which tokens must the user enter to invoke the command? | `user list` |
| Alias | Is there an alternative name that also invokes this command? | `users` can be an alias for a command if declared |

In Spring Shell, a group is metadata used to organize the command listing. A command path is the registered command name parsed when the user enters a command. An alias is an alternative invocation name if declared by the command. These three pieces of metadata do not substitute for one another.

## 2. Groups only organize how commands are displayed

In the annotation model, the `group` attribute of `@Command` specifies the command's display group:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class UserCommands {

    @Command(
        name = "user list",
        group = "User Management",
        description = "List users"
    )
    public String list() {
        return "User list";
    }

    @Command(
        name = "user show",
        group = "User Management",
        description = "View user details"
    )
    public String show() {
        return "User details";
    }
}
```

Both commands are grouped under `User Management` when displayed in help. Their executable paths remain `user list` and `user show`, as determined by the `name` attribute.

You can change the group to another label without altering how the command is invoked:

```java
@Command(
    name = "user list",
    group = "Account Operations",
    description = "List users"
)
public String list() {
    return "User list";
}
```

After this change, users still enter `user list`. Only how the command is categorized in help changes.

Groups can also be declared programmatically with `Command.Builder.group(String)`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.ExitStatus;

@Configuration
class UserCommandConfiguration {

    @Bean
    Command listUsers() {
        return Command.builder()
            .name("user list")
            .group("User Management")
            .description("List users")
            .execute(context -> {
                context.outputWriter().println("User list");
                return ExitStatus.OK;
            })
            .build();
    }
}
```

In both models, `group` describes where the command appears in the help listing. `name` is the registered command name itself.

## 3. Command paths form an ordered sequence of tokens

Spring Shell parses command syntax according to the general form:

```text
CommandSyntax ::= CommandName [SubCommandName]* [Option | Argument]*
```

For example:

```text
user account show --id 42
```

Here `user account show` is the command name and hierarchical path tokens; `--id 42` is an option with its value. The parser evaluates the command path name to locate the registered command.

With Spring Shell 4, `@Command.name` can be declared as a single string or an array of tokens:

```java
@Command(name = "user account show")
public String showAccount() {
    return "Account details";
}
```

Or:

```java
@Command(name = {"user", "account", "show"})
public String showAccount() {
    return "Account details";
}
```

Both approaches describe the exact same command path. Command name tokens can be expressed in multi-word form; the parser treats them as a command path.

This does not mean every parent token must be declared as a separate command. For example, if you only register `user account show`, neither `user` nor `user account` automatically becomes an executable command. They are segments of the path to the registered command. To allow invoking `user` as a standalone command, the application must explicitly register a command named `user`.

## 4. `@CommandGroup` holds both the help label and the path prefix

In Spring Shell 4, `@CommandGroup` allows declaring shared metadata at the class level:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(
    name = "User Management",
    description = "User management operations",
    prefix = "user"
)
public class UserCommands {

    @Command(name = "list", description = "List users")
    public String list() {
        return "User list";
    }

    @Command(name = "show", description = "View user details")
    public String show(@Argument(index = 0) String id) {
        return "User " + id;
    }
}
```

Here there are two distinct effects:

- `name = "User Management"` sets the group name to gather commands in help.
- `prefix = "user"` prepends the `user` token to the command path of the methods in the class.

The commands are invoked as:

```bash
user list
user show 42
```

If you change `name` to `Accounts`, the help label changes accordingly, while the commands remain `user list` and `user show 42`. If you change `prefix` to `account`, the paths become `account list` and `account show 42`, while the group name remains `User Management`.

A prefix can contain multiple tokens, such as `github auth`. When combined with `@Command(name = "login")`, the complete path is `github auth login`. Prefix is the part that affects execution syntax; group name is the display label.

`@CommandGroup` has been available since Spring Shell `4.0.2`. If the project uses `4.0.0` or `4.0.1`, check the version before using this annotation.

## 5. Overriding the group at the method level

If a class holds mostly commands belonging to one group, yet one command needs to appear in a different help group, you can override `group` on `@Command`:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(name = "User Management", prefix = "user")
public class UserCommands {

    @Command(name = "list", description = "List users")
    public String list() {
        return "Users";
    }

    @Command(
        name = "health",
        group = "Diagnostics",
        description = "Check user service"
    )
    public String health() {
        return "User service is healthy";
    }
}
```

`health` is placed under the `Diagnostics` group in help. The class prefix still applies, so the command path remains `user health`. The method-level `group` attribute overrides the group label without removing the prefix or changing the command name.

When designing, use the class-level group as the default and override at the method level only when there is a clear reason. If you override too frequently, the class structure and help groups may stop reflecting the same domain.

## 6. Viewing help output and execution paths separately

Suppose an application registers the following commands:

| Command path | Group |
|---|---|
| `user list` | `User Management` |
| `user show` | `User Management` |
| `user health` | `Diagnostics` |
| `report list` | `Reporting` |
| `report export` | `Reporting` |

When a user runs `help`, the commands are presented by group similar to the illustrative example below:

```text
AVAILABLE COMMANDS

Diagnostics
  user health       Check user service

Reporting
  report export     Export report
  report list       List reports

User Management
  user list         List users
  user show         View user details
```

This illustrates the relationship between groups and command paths; exact formatting, column alignment, and ordering depend on the version and help renderer configuration.

From this listing, users take the command path in the command column to execute. Group names help locate commands by function. Do not take the group name and prepend it to the command path.

## 7. Groups do not create parent commands or enforce execution permissions

A common misconception is thinking a `User Management` group automatically creates a `User Management` parent command, or that every command in the group is invoked through the group name. Spring Shell does not use groups that way.

Example:

```java
@Command(name = "user list", group = "User Management")
public String list() {
    return "Users";
}
```

The command path is `user list`. `User Management` is just a group label. No `User Management` command is created from the `group` attribute.

Similarly, groups do not create parent-child relationships in the registry, do not create aliases, do not control whether a command is available, and do not replace authorization mechanisms. If you need:

- A multi-token path, declare the command name or a class-level prefix.
- An alternative invocation name, declare `alias` on `@Command`.
- To hide a command from the help listing, use the `hidden` attribute.
- To control whether a command is available in a given state, use `availabilityProvider`.
- Business-level authorization, check permissions in the service layer or the application's security mechanism.

Do not use group names as a security or access-control mechanism. They serve only organization and command discovery.

## 8. Comparing group, prefix, command name, and alias

The following table summarizes the role of commonly used attributes:

| Attribute | Where declared | Affects help | Affects invocation |
|---|---|---|---|
| `group` | `@Command` or `Command.Builder.group(...)` | Yes: groups command under a group label | No |
| `@CommandGroup.name` | `@CommandGroup` on class | Yes: shared group name | No |
| `@CommandGroup.description` | `@CommandGroup` on class | Yes: group description if used by the renderer | No |
| `@CommandGroup.prefix` | `@CommandGroup` on class | Not a group label | Yes: prepends token(s) to the command path |
| `@Command.name` | `@Command` on method | Displays command name | Yes: defines the command path |
| `@Command.alias` | `@Command` on method | May be displayed depending on renderer support | Yes: creates alternative invocation names |

When reading code, check the exact attribute before concluding the command structure. If you want a command invoked as `user list`, check `name` or `prefix` combined with `name`. If you only want it displayed in the `User Management` group, check `group` or `@CommandGroup.name`.

## 9. Migrating from Spring Shell 3 to 4

Spring Shell 3 allowed placing `@Command` at the class level to declare a shared command prefix and group for methods. That usage was removed in Spring Shell 4: `@Command` can only be applied to methods. Spring Shell 4 introduced `@CommandGroup` to group methods within the same class.

Conceptual example in v3:

```java
// Spring Shell 3.x
@Command(command = "github auth", group = "GitHub Authentication Commands")
public class GitHubCommands {

    @Command(command = "login")
    public void login() {
        // ...
    }
}
```

Equivalent in v4:

```java
// Spring Shell 4.x
@CommandGroup(
    prefix = "github auth",
    name = "GitHub Authentication Commands"
)
public class GitHubCommands {

    @Command(name = "login")
    public void login() {
        // ...
    }
}
```

In both cases, the group label formats the help output and the prefix forms the beginning of the command path. When upgrading, preserve the exact meaning of each attribute; do not turn a group into a prefix or vice versa.

## 10. Verifying groups and command paths in your application

After declaring commands, verify both aspects independently.

**Check the help output:**

1. Run the application and enter `help`.
2. Check whether related commands appear under the expected group.
3. Check whether method-level `group` properly overrides the class-level group.
4. Check whether command descriptions are clear enough for users to pick the right command.

**Check execution paths:**

1. Read `@Command.name` on each method.
2. If `@CommandGroup.prefix` is present, combine the prefix with the command name to derive the full path.
3. Invoke each path directly in the terminal.
4. Try individual parent tokens to confirm whether they are independently registered commands or merely path segments.
5. Test aliases if declared by the application.

`CommandRegistry` holds the set of commands known to the shell and supports dynamic registration or deregistration of commands. When debugging, inspect the actual command names in the registry to verify a command is registered. Groups only help organize that list for display.

## 11. Hands-on exercise

You are building a CLI for an administration system managing users, roles, and reports. Design both the help output and command paths so users can easily discover and invoke commands.

1. Create the `User Management` group with commands `user list`, `user show`, and `user disable`.
2. Create the `Role Management` group with commands `role list`, `role grant`, and `role revoke`.
3. Create the `Reporting` group with commands `report list` and `report export`.
4. Try declaring groups with `@Command(group = ...)` on each method.
5. Refactor user commands to `@CommandGroup(name = ..., prefix = "user")`, then compare the help output and invocation paths.
6. Change the group name from `User Management` to `Accounts` without changing the prefix. Note what changes and what stays the same.
7. Change the prefix from `user` to `account` without changing the group name. Note the new invocation paths.
8. Try adding method-level `group = "Diagnostics"` to `user health` and verify the prefix still applies.
9. Register only `user account show`; try invoking `user` and `user account` to confirm parent tokens do not automatically become standalone commands.
10. Write a comparison table mapping group label, prefix, command name, command path, and alias for the entire application.

**Deliverables:** source code for the command groups, `help` output, list of tested command paths, and a table explaining the difference between help metadata and execution syntax.

## 12. Design checklist

- [ ] Every command has a `name` that clearly defines its execution path.
- [ ] Groups are used to cluster commands by function in help.
- [ ] A group name is not treated as a command path token unless declared in `name` or `prefix`.
- [ ] `@CommandGroup.name` and `@CommandGroup.prefix` are clearly distinguished.
- [ ] Method-level `group` overrides on class-level groups are intentional and verified.
- [ ] Prefixes and command names combine into meaningful paths without duplicated tokens.
- [ ] Parent tokens are treated as standalone commands only when a corresponding command is registered.
- [ ] Aliases are declared separately when alternative invocation names are needed.
- [ ] Groups are not used to control permissions or availability.
- [ ] Tested both `help` and direct command path invocation in the terminal.

## References

- [Spring Shell Reference Documentation — Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [Spring Shell Reference Documentation — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell Reference Documentation — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell API — `@Command`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell API — `@CommandGroup`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html)
- [Spring Shell v4 Migration Guide — Command Grouping](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
