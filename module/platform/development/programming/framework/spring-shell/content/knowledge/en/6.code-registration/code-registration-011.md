# Avoiding Duplicate Name Registration from Multiple Configuration Sources

A Spring Shell application can declare commands using annotations, create commands in Java code, or receive commands from different configuration modules. When multiple sources create a command with the same name, the registry no longer has a single unambiguous definition for that command name. Users may invoke the wrong behavior, help listings may show unexpected details, or one command may shadow another during registration.

This lesson belongs to the **Programmatic Registration** chapter of Spring Shell. It focuses on identifying registration sources, managing command names and aliases, controlling configuration across profiles/modules, and inspecting the registry to prevent conflicts.

After this lesson, you will be able to:

- Identify the sources that may register the same command.
- Distinguish command names, aliases, and Spring bean names.
- Design naming conventions that avoid conflicts between annotations, programmatic commands, and built-in commands.
- Check for duplicate names before shipping commands into the application.
- Understand the basic differences between `CommandRegistry` in Spring Shell 4.x and `CommandCatalog` in 3.x versions.

## Command Names Are Shell Identifiers

Spring Shell 4.x uses `CommandRegistry` to manage commands known to the application. Every command is identified by name. The registry provides lookup by name, lookup by alias, listing commands, and registering or unregistering commands at runtime.

A command name is part of the CLI surface that users see and type into the terminal. For example, `user list` is a command name; `user` and `list` are parts of the command path. Spring bean names like `userCommands` or `userListCommand` only serve the container's object management. Two commands with different bean names still collide if both declare the CLI name `user list`.

Therefore, when auditing for duplicates, inspect actual command names and aliases—not just method names or bean names.

## Sources That Can Create the Same Command

In Spring Shell 4.x, there are two primary command declaration models:

| Source | How It Is Declared | How Spring Shell Collects It |
| --- | --- | --- |
| Annotation | Method on a Spring bean annotated with `@Command`. | Command scanning creates commands from declared methods. |
| Programmatic | Bean of type `Command`, typically built with `Command.builder()`. | `CommandRegistry` automatically picks up command beans in the application context. |
| Built-in commands | Commands provided by Spring Shell or extension modules. | The module's auto-configuration registers commands into the application. |
| Dynamic registration | Application code calls the registry's registration API at runtime. | Commands are added or removed directly via `CommandRegistry`. |

These sources can coexist in the same application context. For example, one module defines `user list` using `@Command`, while another creates a `Command` bean also named `user list`. Having different bean names does not prevent a command name collision.

With Spring Shell 4.x, Spring Boot automatically enables command scanning when using auto-configuration. Plain Spring Framework applications need to enable discovery with `@EnableCommand`. Use the proper mechanism for your application style; do not add a second discovery configuration for the same command classes unless there is an explicit need.

### Example Conflict Between Annotation and Programmatic Commands

Suppose the user module declares a command with annotations:

```java
import org.springframework.stereotype.Component;
import org.springframework.shell.core.command.annotation.Command;

@Component
class UserCommands {

    @Command(name = "user list", description = "List users")
    public String listUsers() {
        return "User list";
    }
}
```

Meanwhile, another configuration class creates a command with the same name:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
class LegacyUserCommandConfiguration {

    @Bean
    Command legacyUserListCommand() {
        return Command.builder()
            .name("user list")
            .execute(ctx -> ctx.outputWriter().println(
                "User list from legacy handler"));
    }
}
```

The two definitions have different bean names yet share the command name `user list`. The application now has two owners for the same CLI entry point. Choose one definition as the owner, then remove, rename, or exclude the other configuration from the application context.

## Both Primary Names and Aliases Must Be Unique

A command can have multiple aliases so users can invoke it quickly or preserve compatibility with legacy syntax. In Spring Shell 4.x, `@Command` has an `alias` attribute; programmatic commands can declare aliases via the builder.

```java
@Command(
    name = "user list",
    alias = {"users", "user ls"},
    description = "List users")
public String listUsers() {
    return "User list";
}
```

A programmatic command can declare the same intent:

```java
@Bean
Command userListCommand() {
    return Command.builder()
        .name("user list")
        .aliases("users", "user ls")
        .execute(ctx -> ctx.outputWriter().println("User list"));
}
```

When checking for conflicts, inspect all four cases:

1. A command's primary name collides with another command's primary name.
2. A command's primary name collides with another command's alias.
3. A command's alias collides with another command's primary name.
4. Aliases of two different commands collide with each other.

For instance, if `user list` has the alias `users`, no other command should use `users` as its primary name. Likewise, two different commands should not both declare the alias `ls` if they live in the same lookup scope.

An alias is an alternative name for an existing command. If the goal is to rename a command, you can keep the old name as an alias during a transition period. There is no need to create a second command just to forward to the same behavior.

## Naming Conventions to Reduce Collisions

Standardize a naming convention by functional domain and action. In multi-module applications, using prefixes makes ownership clear in command names:

| Functional Domain | Suggested Commands | Meaning |
| --- | --- | --- |
| Users | `user list`, `user create`, `user delete` | User management operations. |
| Reports | `report list`, `report export` | Reporting operations. |
| Configuration | `config show`, `config reload` | Application configuration operations. |
| Background jobs | `job list`, `job run`, `job status` | Job management operations. |

Short names like `list`, `show`, and `run` are easily claimed by multiple modules at once. Naming commands with a `domain action` structure clarifies scope and helps users discover commands via `help`.

Standardize lowercase casing and spacing across the project. For example, use `user list` across all sources rather than mixing `User List`, `user-list`, and `user  list`. Do not rely on registration sources automatically normalizing different spellings into one identical name.

Spring Shell 4.x allows `@CommandGroup` to assign a shared prefix to a group of methods. Example:

```java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(prefix = "user", name = "User Commands")
class UserCommands {

    @Command(name = "list", description = "List users")
    public String list() {
        return "User list";
    }

    @Command(name = "create", description = "Create user")
    public String create() {
        return "User created";
    }
}
```

Commands in the group receive full names such as `user list` and `user create`. When checking for duplicates, check the full name after applying the group prefix—not just the method names `list` or `create`.

## Avoiding Duplicate Registration via Component Scanning and Configuration

A common cause is bringing the same command class into the context through multiple configurations. For example, a package is already covered by component scanning while another configuration imports or declares an additional bean factory for the same command class.

Audit the following points:

- Is a package containing commands scanned by multiple independent configurations?
- Is a `@Command` class also manually wrapped into a command bean?
- Are multiple `@Bean` methods creating the same command name across different modules?
- Is a configuration imported multiple times across `@Configuration` classes?
- Can profile- or property-based configurations both be active in a deployment environment?

### Profile-Based Configuration

Two commands with the same name can live in alternative configurations if the application guarantees only one profile is active per run:

```java
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;
import org.springframework.shell.core.command.annotation.Command;

@Component
@Profile("legacy-user-cli")
class LegacyUserCommands {

    @Command(name = "user list")
    public String list() {
        return "List from legacy system";
    }
}

@Component
@Profile("modern-user-cli")
class ModernUserCommands {

    @Command(name = "user list")
    public String list() {
        return "List from modern system";
    }
}
```

This design is only safe when the two profiles are mutually exclusive in every environment. If an environment accidentally enables both `legacy-user-cli` and `modern-user-cli`, both definitions load together. Verify profiles for integration tests, staging, production, and default configuration.

If two implementations are alternatives for the same feature, consider using a single orchestrating bean or explicit conditional configuration to select the implementation while declaring the command name in only one place.

## Do Not Rely on Registration Order to Resolve Name Collisions

Spring Shell 4.x's `CommandRegistry` describes commands as objects uniquely identified by name. The API provides `getCommandByName`, `getCommandByAlias`, `getCommands`, `registerCommand`, and `unregisterCommand`.

The public API documentation does not promise a stable contract applications can rely on when two sources register the same name—such as always picking the first command or always overwriting with the last one. Therefore, do not design applications assuming bean initialization order picks the winning implementation. Detect and fix configuration conflicts before release.

In particular, never use these practices as a command management strategy:

- Reordering `@Bean` declarations hoping the desired command gets registered last.
- Relying on package component-scan ordering.
- Relying on `@Configuration` import ordering.
- Defining two commands with the same name and manually checking which one happens to run in production.

If you want to override a built-in or legacy command, use the official configuration mechanism of your Spring Shell version to remove the old definition, or pick a new command name. Any replacement should have a test verifying that the final command in the registry points to the intended implementation.

## Inspecting the Command List in Spring Shell 4.x

Once the application context is created, you can retrieve `CommandRegistry` and inspect the loaded commands:

```java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;

void printRegisteredCommands(CommandRegistry registry) {
    for (Command command : registry.getCommands()) {
        System.out.printf(
            "name=%s, aliases=%s%n",
            command.getName(),
            command.getAliases());
    }
}
```

You can look up a specific name:

```java
Command command = registry.getCommandByName("user list");
Command aliasTarget = registry.getCommandByAlias("users");
```

If the result is `null`, that name is not in the registry at check time. If a result is returned, inspect `getName()`, `getAliases()`, and the command's description to confirm the expected implementation was loaded.

Inspecting the registry reveals the final state the shell uses. To catch all duplicate definitions before the registry processes them, inspect the set of declarations from all configuration sources in a test or configuration validation step.

### Example Validating Names and Aliases Across Input Commands

You can use a standalone check function before commands enter the registry. It accepts all commands collected from configuration sources and fails if any invocation string is owned by multiple distinct commands:

```java
import java.util.Collection;
import java.util.LinkedHashMap;
import java.util.Map;

import org.springframework.shell.core.command.Command;

final class CommandNameValidator {

    private CommandNameValidator() {
    }

    static void verifyUniqueNames(Collection<Command> commands) {
        Map<String, Command> owners = new LinkedHashMap<>();

        for (Command command : commands) {
            claim(owners, command.getName(), command);
            for (String alias : command.getAliases()) {
                claim(owners, alias, command);
            }
        }
    }

    private static void claim(
            Map<String, Command> owners,
            String invocation,
            Command command) {

        Command previous = owners.putIfAbsent(invocation, command);
        if (previous != null && previous != command) {
            throw new IllegalStateException(
                "Command name or alias '" + invocation + "' is used by both '"
                    + previous.getName() + "' and '" + command.getName() + "'");
        }
    }
}
```

This function checks both primary names and aliases. To be meaningful, the input collection must include commands from every controlled source—annotation commands, programmatic commands, and extension commands added by the application. Do not pass only a subset from one module and treat that as a system-wide check.

You can call this validator in an integration test against the commands assembled for the target profile. If the application supports multiple profiles or feature flag combinations, run the check for every supported combination.

## Testing to Prevent Regressions

A good test should verify both command names and behavior. You can structure checks in layers:

1. **Catalog check:** the set of primary names and aliases contains no duplicates across different commands.
2. **Application context check:** boot the context with environment-accurate profiles and properties, then verify required commands are registered.
3. **Registry check:** use `getCommands()` to inspect the actual command list; use `getCommandByName()` and `getCommandByAlias()` to verify critical names.
4. **Execution check:** invoke commands prone to collision and assert the right handler executes.
5. **Configuration matrix check:** boot contexts for profiles/feature flags that can appear in deployment.

In an integration test that boots the application context, you can inject all `Command` beans to validate the name and alias catalog:

```java
import java.util.List;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.core.command.Command;

class UserCommandTests {

    @Autowired
    List<Command> commands;

    @Test
    void allCommandNamesAndAliasesAreUnique() {
        CommandNameValidator.verifyUniqueNames(commands);
    }
}
```

The `Command` list should include commands generated from `@Command` methods, programmatic command beans, and extension commands supplied by the application. After validating the catalog, you can use `ShellTestClient` to verify that invoking the command runs the intended handler:

```java
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;

ShellScreen screen = client.sendCommand("user list");
ShellAssertions.assertThat(screen).containsText("User list");
```

Catalog checks catch name and alias conflicts; shell tests confirm the end-to-end path from command name to output.

## Notes When Working with Spring Shell 3.x

In Spring Shell 3.x, the programmatic API primarily uses `CommandRegistration` and `CommandCatalog`. Applications can declare `CommandRegistration` as beans, register directly via `CommandCatalog`, or extend the catalog with `CommandCatalogCustomizer` and `CommandResolver`. The 3.x line also uses `@EnableCommand` or `@CommandScan` to enable command discovery, even with Spring Boot.

`CommandCatalog` provides `register(...)`, `unregister(...)`, and `getRegistrations()`. Registrations are mapped by command name. Thus, the same naming principles apply: gather all registration sources and check for duplicates before inserting into the catalog.

Spring Shell 4.x changed the programmatic model to `Command` and `CommandRegistry`. Do not mix 3.x `CommandRegistration`/`CommandCatalog` examples with 4.x `Command`/`CommandRegistry` APIs in the same configuration without a well-designed adapter layer.

## Built-In Commands Are Also in Scope

Spring Shell ships built-in commands such as `help`, `clear`, `script`, and `version`; when using JLine, `history` may also be present. Extension modules can introduce their own commands too. When naming application commands, check which commands are already loaded by dependencies so you do not shadow them.

If you need to alter a built-in command's behavior, first check the toggle or replacement mechanism supported by your Spring Shell version. Adding a command with the same name without handling the existing one can yield unpredictable configuration. Unless compatibility specifically requires otherwise, choose names aligned with your application's business domain.

## Pre-Release Checklist

- [ ] Every command has a unique primary name across the entire application.
- [ ] No alias collides with another command's primary name or alias.
- [ ] Command names account for prefixes from `@CommandGroup` or group configuration.
- [ ] The same feature is not registered simultaneously via `@Command` and a `Command` bean.
- [ ] Imported modules and component scans do not create two sources registering the same name.
- [ ] Profiles and feature flags cannot activate same-named implementations simultaneously.
- [ ] Names do not collide with built-in commands or commands from extension dependencies.
- [ ] Integration tests verify the registry and confirm the right handler executes for critical commands.
- [ ] Conflict resolution never depends on initialization or registration order.

Centralized command name management keeps the CLI surface stable as an application grows into multiple modules. Each name has a clear owner, aliases are governed alongside primary names, and configuration sources are verified before deployment.

## References

- [Spring Shell 4.0.4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html): annotation and programmatic models, and the role of `CommandRegistry`.
- [Spring Shell 4.x API — CommandRegistry](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandRegistry.html): looking up commands, aliases, listing, and registering/unregistering commands.
- [Spring Shell 4.x API — Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html): command name, aliases, and builder.
- [Spring Shell 4.x API — `@Command`](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html): declaring name, aliases, and group on command methods.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): programmatic registration model changes between Spring Shell 3.x and 4.x.
- [Spring Shell 3.3.4 — Command Catalog](https://docs.spring.io/spring-shell/reference/3.3/appendices/techintro/commandcatalog.html): `CommandCatalog`, `CommandCatalogCustomizer`, and `CommandResolver` in the 3.x line.
