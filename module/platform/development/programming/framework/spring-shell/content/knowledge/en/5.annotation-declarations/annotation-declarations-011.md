# `@CommandGroup` and Group Prefixes in Spring Shell 4.x

When a Spring Shell application has many commands, users need a memorable structure to find and invoke them. Spring Shell 4 provides the `@CommandGroup` annotation to bundle related commands in the same class, assign a group name, and declare a shared prefix for command paths.

The two values `name` and `prefix` solve two different problems: `name` describes the group so commands appear together in help output; `prefix` is the leading portion of the command name users must type. Understanding this difference helps you design a CLI with consistent namespaces, such as `user list`, `user show`, and `user disable`.

This lesson focuses on the Spring Shell 4.x annotation API. `@CommandGroup` was introduced in version 4.0.2; if your project is on 4.0.0 or 4.0.1, upgrade to a version that includes this annotation or use a declaration style suited to your current version.

## 1. Why Group Commands?

A small CLI might have only a few top-level commands. As a product grows, the command count expands across business domains such as users, permissions, reporting, configuration, and operations. If every command sits in a flat list, names easily collide, help output becomes long, and users struggle to tell which commands belong to the same feature area.

Command grouping solves two issues:

- **Discovery organization:** related commands are displayed together under the same group in `help` output and command listings.
- **Command name organization:** a shared prefix creates a namespace for commands, reducing naming collision risks and helping users predict command paths.

For example, an administration tool might organize commands as follows:

| Business Domain | Prefix | Full Command |
|---|---|---|
| User Management | `user` | `user list` |
| User Management | `user` | `user show` |
| User Management | `user` | `user disable` |
| Report Management | `report` | `report list` |
| Report Management | `report` | `report export` |

The prefix forms the path users invoke. The group name is the label used to cluster commands in help. Both values may share the same business concept, though they do not need to match word-for-word.

## 2. What Is `@CommandGroup`?

`@CommandGroup` lives in the package:

```java
org.springframework.shell.core.command.annotation.CommandGroup
```

The annotation marks a class as a command group. In the 4.x API, it has these key characteristics:

- Applied at the class level (`@Target(TYPE)`).
- Retained at runtime (`@Retention(RUNTIME)`) so Spring Shell can read metadata during command registration.
- Meta-annotated with `@Component`, so a class marked with `@CommandGroup` is a Spring component candidate discoverable via component scanning.
- Introduced in Spring Shell `4.0.2`.

The three attributes of the annotation:

| Attribute | Meaning | Default Value |
|---|---|---|
| `name` | Display name / identifier for the command group | Empty string |
| `description` | Description of the command group | Empty string |
| `prefix` | Shared prefix prepended to command names in the group | Empty string |

Minimal example:

```java
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(
    name = "User Management",
    description = "User management operations",
    prefix = "user"
)
public class UserCommands {
    // @Command methods are declared inside the class.
}
```

`@CommandGroup` declares shared metadata for the class. Each invocable operation still needs `@Command` on its corresponding method.

## 3. How Do `prefix` and `name` Differ?

This is the most important distinction when using `@CommandGroup`.

**`name` is the group name.** It indicates which commands belong to the same functional group. It serves command listing and help organization. Users do not type the group name just because a group name is declared in the annotation.

**`prefix` is the command path prefix.** Spring Shell joins the shared prefix with the method's command name. If the prefix is `user` and a method has `@Command(name = "list")`, the command is invoked as `user list`.

Example:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(
    name = "User Management Commands",
    prefix = "user"
)
public class UserCommands {

    @Command(name = "list", description = "List users")
    public String list() {
        return "User list";
    }

    @Command(name = "show", description = "View details for a user")
    public String show(@Argument(index = 0, description = "User ID") String id) {
        return "User details " + id;
    }
}
```

Invocable commands:

```text
user list
user show 42
```

Meanwhile, `User Management Commands` is the group label used when presenting the help listing. Do not invoke `User Management Commands list` unless that is literally the declared command name.

### Prefixes Can Have Multiple Words

A prefix does not have to be a single token. Example:

```java
@CommandGroup(
    name = "GitHub Authentication Commands",
    prefix = "github auth"
)
public class GitHubAuthenticationCommands {

    @Command(name = "login", description = "Log in to GitHub")
    public String login() {
        return "Logged in to GitHub";
    }

    @Command(name = "logout", description = "Log out of GitHub")
    public String logout() {
        return "Logged out of GitHub";
    }
}
```

The full command names are `github auth login` and `github auth logout`. The prefix supplies the leading tokens; the name declared in `@Command` supplies the rest of the path.

### Empty Prefix

If you omit the `prefix` attribute, its default is an empty string. In that case, the command name declared on the method is the complete command path. The group can still carry a `name` to organize commands in help without adding a namespace to invocations.

```java
@CommandGroup(name = "Diagnostics")
public class DiagnosticsCommands {

    @Command(name = "health", description = "Check service health")
    public String health() {
        return "UP";
    }
}
```

In this example, the command is invoked as `health`; `Diagnostics` is the group name.

## 4. Declaring Multiple Commands in a Group

Typically, commands from the same business domain live in one class. This layout lets them share services, repositories, or session state when needed.

Example account management class:

```java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(
    name = "Account Management",
    description = "Account administration operations",
    prefix = "account"
)
public class AccountCommands {

    @Command(name = "list", description = "List accounts")
    public String listAccounts() {
        return "Displaying account list";
    }

    @Command(name = "show", description = "View an account")
    public String showAccount(
            @Argument(index = 0, description = "Account ID") String accountId) {
        return "Account: " + accountId;
    }

    @Command(name = "lock", description = "Lock an account")
    public String lockAccount(
            @Argument(index = 0, description = "Account ID") String accountId) {
        return "Lock request submitted for account " + accountId;
    }
}
```

`@CommandGroup` is already a component stereotype, so you do not need to add `@Component` just to make this class a component. If your project follows a custom convention, you may use an application-specific stereotype; what matters is that the class enters the Spring application context.

For the commands in this example, the invocation paths are:

```bash
account list
account show 42
account lock 42
```

When running `help`, these commands appear under the `Account Management` group. Each command still keeps its own description so users understand what it does.

## 5. Group Name vs. Per-Command Group

`@CommandGroup.name` sets the group name at the class level. If one command needs to appear in a different group, the `group` attribute on `@Command` can override the class-level group name.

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
        description = "Check user service connectivity",
        group = "Diagnostics"
    )
    public String health() {
        return "User service is healthy";
    }
}
```

In this case, the `group` attribute on the `health` command takes precedence over the class-level group name when organizing commands in help. This attribute controls display grouping, not command renaming. Check `help` output after applying overrides to confirm the layout suits your CLI.

Use overrides selectively. If most commands in a class belong to one business domain, let `@CommandGroup.name` serve as the shared value. Only set `@Command(group = ...)` when a specific operation genuinely belongs in another presentation group.

## 6. `@CommandGroup.prefix` Is Not an Option Prefix

The word `prefix` can cause confusion because older Spring Shell versions had a `prefix` attribute on command annotations to configure option prefixes. In Spring Shell 4, `@CommandGroup.prefix` has a different meaning: it forms the leading part of the command name.

For options, use `@Option` and declare a short name or long name:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Option;

@CommandGroup(name = "User Management", prefix = "user")
public class UserCommands {

    @Command(name = "search", description = "Search users")
    public String search(
            @Option(shortName = 's', longName = "status", description = "Status") String status) {
        return "Searching users with status " + status;
    }
}
```

Invoke the command:

```bash
user search --status ACTIVE
user search -s ACTIVE
```

Here:

- `user` is the prefix added to the command path by `@CommandGroup`.
- `search` is the command name declared by `@Command`.
- `--status` and `-s` are option names declared by `@Option`.

The group prefix does not alter option naming rules and does not automatically generate options for commands.

## 7. Registering Command Groups in a Spring Application

Annotations only take effect when the class containing commands is registered in the Spring application context and command discovery is enabled.

### With Spring Boot

In a Spring Boot application, command scanning is enabled automatically by auto-configuration. Place `@CommandGroup` classes in packages within the application's component scan scope. You do not need to add `@EnableCommand` or `@CommandScan` just to discover commands in a standard Boot application.

Example package layout:

```text
com.example.admin
├── AdminApplication.java
└── commands
    ├── AccountCommands.java
    └── ReportCommands.java
```

If `AdminApplication` uses `@SpringBootApplication` in package `com.example.admin`, command classes beneath that package are discovered by component scanning. Because `@CommandGroup` carries the `@Component` meta-annotation, eligible group classes become Spring beans.

### Without Spring Boot

If you build a Spring context manually, enable command discovery via `@EnableCommand` and specify the command classes as documented for the 4.x release.

```java
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.annotation.EnableCommand;

@Configuration
@EnableCommand({AccountCommands.class, ReportCommands.class})
class ShellConfiguration {
}
```

After registration, inspect the application context and generated command list. If a class lies outside the scan scope or is not registered, the annotations may be valid yet the commands will not appear in the shell.

## 8. Splitting Groups by Business Domain

A group should bring together commands that share a common purpose and usage pattern. Avoid stuffing every command in the application into a single class merely because declaring them in one place feels faster.

Example group division:

| Command Class | Group Name | Prefix | Sample Commands |
|---|---|---|---|
| `AccountCommands` | `Account Management` | `account` | `list`, `show`, `lock`, `unlock` |
| `RoleCommands` | `Role Management` | `role` | `list`, `grant`, `revoke` |
| `ReportCommands` | `Reporting` | `report` | `list`, `export`, `status` |
| `SystemCommands` | `System Operations` | `system` | `health`, `info`, `shutdown` |

Designing prefixes around nouns or business domains usually helps users predict commands. Action verbs fit best in subcommand names, such as `account lock`, `account unlock`, and `report export`.

Before finalizing prefixes, check all full command paths for duplicates. For example, two groups both using prefix `user` and both defining a `list` subcommand produce the exact same path `user list`. Change a prefix or command name so every path carries a distinct meaning.

## 9. Comparing the Declarative and Programmatic Models

`@CommandGroup` is for the annotation-based declarative model. In the programmatic model, you can set a group per command with `Command.Builder.group(String)` and declare the full command name with `name(String)`.

Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.ExitStatus;

@Configuration
class ProgrammaticCommandConfiguration {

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

In this approach, the full command name and group label are declared directly on the command. `Command.Builder.group(...)` is not equivalent to placing `@CommandGroup` on a class; when using the programmatic model, manage prefixes inside command names according to your application's conventions.

Both models can coexist in the same application. Still, keep naming and grouping rules consistent so users do not have to learn two different invocation styles for similar commands.

## 10. Common Errors

| Symptom | Common Cause | Fix |
|---|---|---|
| `@CommandGroup` cannot be resolved | Project uses Spring Shell earlier than 4.0.2 | Check dependency version and upgrade to a supporting release |
| Command does not appear in `help` | Group class not component-scanned or command discovery not enabled | Check package, Spring bean status, and `@EnableCommand` config if not using Boot |
| `list` fails to run while `user list` works | Command has prefix `user` | Use the full path formed by the prefix and command name |
| User types the group name instead of the prefix | Confused `name` with `prefix` | Use `prefix` when invoking commands; use `name` to organize help |
| All commands appear under an unexpected group | Method-level `group` overrides class-level group name | Inspect the `group` attribute on each `@Command` |
| Duplicate command paths | Multiple groups produce the same prefix and subcommand name | Rename a prefix or command so every path is unique |
| Options confused with group prefix | Trying to change option prefixes via `@CommandGroup.prefix` | Declare options with `@Option(shortName, longName)` |
| Old code fails to compile after upgrade | Using `@Command` on a class or v3's `command` attribute | Move group metadata to `@CommandGroup`; rename command attribute to `name` on methods |

## 11. Practice Exercise

You are building a CLI for an administration system with two functional domains: account management and report export. Organize the commands using Spring Shell 4.x.

1. Create `AccountCommands` with `@CommandGroup(name = "Account Management", prefix = "account")`.
2. Declare `list`, `show`, and `disable` commands using `@Command` on methods.
3. Create `ReportCommands` with group name `Reporting` and prefix `report`; declare `list` and `export`.
4. Use `@Argument` or `@Option` for input parameters on at least two commands.
5. Start the application and confirm `help` displays commands organized into two groups.
6. Run `account show 42` and `report export --format csv`; confirm prefixes and command names combine properly.
7. Try setting `group = "Diagnostics"` on one command in `AccountCommands`, then observe how that command is grouped in help.
8. Intentionally create a duplicate command path, observe the registration outcome, and adjust the prefix or command name to resolve the conflict.
9. Write a command using `Command.Builder` with a full name and custom group; compare it with using `@CommandGroup`.

**Deliverables:** two command classes, registration configuration, screenshots or text captures of `help` output, executed commands, and a table mapping group name, prefix, and subcommand to the full command path.

## 12. Pre-Release Checklist for Command Groups

- [ ] Spring Shell version is `4.0.2` or newer.
- [ ] `@CommandGroup` is placed on the class containing command methods.
- [ ] The group class is Spring-managed and within component scan or command discovery scope.
- [ ] `name` is used to label the group in help.
- [ ] `prefix` is used to form the leading segment of command paths.
- [ ] Methods are annotated with `@Command` using the `name` attribute.
- [ ] Every command has a clear description and explicitly declared arguments/options.
- [ ] Method-level `group` attributes override the class group only intentionally.
- [ ] No duplicate command paths exist across groups.
- [ ] Tested `help` and directly invoked commands using their full paths.
- [ ] Group prefixes are not confused with option names or group labels.

## References

- [Spring Shell Reference Documentation — Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [Spring Shell API — `@CommandGroup`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html)
- [Spring Shell API — `@Command`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell Reference Documentation — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell v4 Migration Guide — Command Grouping](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
