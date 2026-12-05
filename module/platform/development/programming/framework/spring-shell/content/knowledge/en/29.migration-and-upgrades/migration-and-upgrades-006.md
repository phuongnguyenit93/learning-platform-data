# Replacing Class-Level Command Grouping with the 4.x Equivalent

In Spring Shell 3.x, the @Command annotation could be placed at the class level to provide a shared prefix and group metadata for command methods inside it. Starting in Spring Shell 4, @Command is only allowed on methods. The mechanism for class-level command grouping is separated into the @CommandGroup annotation.

When upgrading, you must accurately migrate two distinct concepts: the prefix used to build the command path and the group name used to organize commands in the help screen. @CommandGroup clearly expresses these two concepts through prefix and name. This lesson uses Spring Shell 4.0.4; @CommandGroup was introduced in 4.0.2.

## 1. Understand Class-Level Command Grouping in Spring Shell 3.x

In the new annotation model of Spring Shell 3.x, @Command could be placed on a class or a method. When placed on a class, command methods inherit shared metadata. Example:

~~~java
import org.springframework.shell.command.annotation.Command;

@Command(
        command = "github auth",
        group = "GitHub Authentication Commands")
class GitHubCommands {

    @Command(command = "login", description = "Log in to GitHub")
    public String login() {
        return "Logged in to GitHub.";
    }

    @Command(command = "logout", description = "Log out from GitHub")
    public String logout() {
        return "Logged out from GitHub.";
    }
}
~~~

The class-level prefix github auth is combined with the method-level command name. Users invoke:

~~~text
github auth login
github auth logout
~~~

group is the group label displayed when listing commands or viewing help. It does not add any segment to the command path. The command prefix is what determines the leading part of the command name.

## 2. The Equivalent in Spring Shell 4.x

In Spring Shell 4, @Command is only placed on methods. Use @CommandGroup at the class level to declare the shared prefix and group:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(
        prefix = "github auth",
        name = "GitHub Authentication Commands")
class GitHubCommands {

    @Command(name = "login", description = "Log in to GitHub")
    public String login() {
        return "Logged in to GitHub.";
    }

    @Command(name = "logout", description = "Log out from GitHub")
    public String logout() {
        return "Logged out from GitHub.";
    }
}
~~~

Users still invoke the exact same commands:

~~~text
github auth login
github auth logout
~~~

@CommandGroup has three attributes:

| Attribute | Meaning | Example |
|---|---|---|
| prefix | Prefix prepended to the names of commands in the class | github auth |
| name | Group name displayed in help | GitHub Authentication Commands |
| description | Description of the command group | Manage GitHub login and sessions |

@CommandGroup is meta-annotated as a Spring component, so the class still needs to be within the application's component scan scope. This annotation both describes the command group and lets Spring recognize the class as a bean.

## 3. Distinguish prefix, group name, and command name

These three values serve different roles. Do not copy the same string into all three attributes.

~~~java
@CommandGroup(
        prefix = "github auth",
        name = "GitHub Authentication Commands",
        description = "Manage GitHub authentication")
class GitHubCommands {

    @Command(name = "login", description = "Log in to GitHub")
    public String login() {
        return "Logged in.";
    }
}
~~~

In this example:

- prefix is github auth.
- name is GitHub Authentication Commands.
- @Command.name is login.
- The full command name is github auth login.

If prefix is omitted, the command will simply be named login; the group's name does not automatically become a command prefix. Conversely, if prefix is set to github auth while the method name is already github auth login, the path can end up with duplicated leading segments. Let prefix and the method name each own their distinct parts of the command path.

## 4. Migration Mapping Table from 3.x to 4.x

| Spring Shell 3.x | Spring Shell 4.x | Notes |
|---|---|---|
| @Command(command = "github auth") on class | @CommandGroup(prefix = "github auth") | Migrate command prefix |
| @Command(group = "GitHub Authentication Commands") on class | @CommandGroup(name = "GitHub Authentication Commands") | Migrate group label |
| @Command(command = "login") on method | @Command(name = "login") on method | command renamed to name |
| @Command(group = "Special Commands") on method | @Command(group = "Special Commands") on method | Can override the class-level group |
| @Command(description = "...") on method | @Command(description = "...") on method | Command description remains on method |

Short migration example:

~~~java
// Spring Shell 3.x
@Command(command = "customer admin", group = "Customer Administration")
class CustomerAdminCommands {
    @Command(command = "disable")
    public void disable() { }
}

// Spring Shell 4.x
@CommandGroup(prefix = "customer admin", name = "Customer Administration")
class CustomerAdminCommands {
    @Command(name = "disable")
    public void disable() { }
}
~~~

## 5. @CommandGroup Was Added in Spring Shell 4.0.2

@CommandGroup does not exist in 4.0.0 and 4.0.1. Javadoc marks this annotation Since: 4.0.2. Therefore, if the application is on 4.0.0 or 4.0.1, upgrade to at least 4.0.2 before using this annotation. This lesson uses 4.0.4.

Do not confuse @CommandGroup with the group attribute on @Command. The method-level group attribute still exists in 4.x and is used to specify a custom group for an individual command. @CommandGroup declares a default group name and shared prefix for methods in a class.

## 6. Override the Group for a Specific Command

Usually, commands in the same class belong to the same group. If a method specifies its own group, the method-level value takes precedence for that command.

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(prefix = "github", name = "GitHub Commands")
class GitHubCommands {

    @Command(name = "login", description = "Log in to GitHub")
    public String login() {
        return "Logged in.";
    }

    @Command(
            name = "token rotate",
            group = "Credential Management",
            description = "Rotate access token")
    public String rotateToken() {
        return "Token rotation requested.";
    }
}
~~~

In this example, both commands still have the github prefix. The login command belongs to the default group GitHub Commands; the token rotate command belongs to the Credential Management group. The group attribute changes the group label, not the prefix.

## 7. When Only a Display Group Is Needed, Without a Prefix

Not every 3.x application used class-level @Command to create a prefix. Some applications only needed to group commands together under the same help section. In that case, migrate only the group name:

~~~java
@CommandGroup(name = "Customer Administration")
class CustomerCommands {

    @Command(name = "customer list")
    public String list() {
        return "Customer list.";
    }

    @Command(name = "customer disable")
    public String disable() {
        return "Customer disabled.";
    }
}
~~~

The command names remain customer list and customer disable. @CommandGroup.name only controls the display group. Do not add prefix = customer in this case because the command names already include it; adding a prefix would duplicate it into customer customer list.

## 8. If the Application Uses Legacy @ShellCommandGroup

Spring Shell 3.x has two annotation models. The new annotation model uses @Command at the class/method level. The legacy model uses @ShellComponent, @ShellMethod, and optionally @ShellCommandGroup at the class or package level.

Legacy example:

~~~java
import org.springframework.shell.standard.ShellCommandGroup;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;

@ShellComponent
@ShellCommandGroup("Customer Administration")
class CustomerCommands {

    @ShellMethod(key = "customer list", value = "List customers")
    public String list() {
        return "Customer list.";
    }
}
~~~

In Spring Shell 4, legacy annotations such as @ShellComponent, @ShellMethod, @ShellOption, and @ShellCommandGroup have been removed. For the example above, migrate to:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(name = "Customer Administration")
class CustomerCommands {

    @Command(name = "customer list", description = "List customers")
    public String list() {
        return "Customer list.";
    }
}
~~~

Here only name is set, not prefix, because the command name is already customer list. Legacy @ShellCommandGroup only sets the group label; it does not automatically create a command prefix. If the application wants a shared prefix, add prefix intentionally and adjust method command names accordingly.

## 9. Migrating Groups Declared at the Package Level

Legacy @ShellCommandGroup could be placed in package-info.java to apply a group label to commands in that package. @CommandGroup in 4.x has @Target(TYPE), meaning it can only be placed on classes.

If a package previously had:

~~~java
@ShellCommandGroup("Customer Administration")
package com.example.customer.commands;

import org.springframework.shell.standard.ShellCommandGroup;
~~~

You cannot move this annotation as-is to package-info.java in 4.x. There are two options:

1. Create one or more command classes organized by functional area and place @CommandGroup(name = "Customer Administration") on each class.
2. If the group is small and does not need class grouping, set group = "Customer Administration" on each @Command method.

Choose an organization structure so that help groups reflect an understandable command hierarchy. Do not create one giant class just to group every command in a package if those commands are not functionally related.

## 10. Class-Level Metadata That Does Not Automatically Transfer to @CommandGroup

@CommandGroup only has three attributes: prefix, name, and description. It is not a full replica of class-level @Command in 3.x.

If the old class-level @Command declared other metadata, move it to the corresponding methods:

| 3.x class-level metadata | Handling in 4.x |
|---|---|
| command | @CommandGroup(prefix = ...) |
| group | @CommandGroup(name = ...) |
| description | @CommandGroup(description = ...) if it describes the group; if it describes individual commands, place @Command(description = ...) on methods |
| alias | Move necessary aliases to @Command(alias = ...) on each method; @CommandGroup has no prefix alias |
| hidden | Move to @Command(hidden = ...) for each command that should be hidden |
| interactionMode | Review the design because InteractionMode was removed in 4.x; mode is chosen at the shell level |

Inspect each old class-level attribute rather than swapping the annotation and deleting the rest. In particular, class-level aliases have no equivalent attribute on @CommandGroup; declare explicit aliases per command or design explicit alias commands.

## 11. Command Registration After Migrating to 4.x

@CommandGroup is meta-annotated with @Component, yet the class still must be within Spring's scan scope. @Command methods must belong to a Spring-managed bean.

With Spring Boot 4 and Spring Shell 4, command scanning is enabled automatically by auto-configuration. You do not need to add @CommandScan as in the 3.x model. If not using Spring Boot, use @EnableCommand to enable command discovery.

Spring Boot application example:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
class SpringShellApplication {

    public static void main(String[] args) {
        SpringApplication.run(SpringShellApplication.class, args);
    }
}
~~~

Place the GitHubCommands class in a package scanned by @SpringBootApplication. If component scanning is restricted or excludes the command package via excludeFilters, commands will not be registered even if the annotations are right.

## 12. When Using Programmatic Command Registration

@CommandGroup applies to annotation-based command classes. If the application defines commands with Command.Builder, declare the full command name and group directly on the builder:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.ExitStatus;

@Bean
Command githubLoginCommand() {
    return Command.builder()
            .name("github auth login")
            .group("GitHub Authentication Commands")
            .execute(context -> {
                context.outputWriter().println("Logged in to GitHub.");
                return ExitStatus.OK;
            });
}
~~~

In this model, name(...) is the full command path; group(...) is the display label. There is no class-level @CommandGroup to automatically prepend a prefix to programmatically created commands.

## 13. Common Migration Errors

| Symptom | Cause | Fix |
|---|---|---|
| @Command does not compile on class | 4.x only allows the annotation on methods | Replace class annotation with @CommandGroup |
| @CommandGroup not found | Using 4.0.0/4.0.1 or wrong dependency | Upgrade to 4.0.2 or later and check core module |
| Command has duplicated prefix | Prefix was already in method name while also adding @CommandGroup.prefix | Choose one place responsible for the prefix |
| Help group name turned into command name | Accidentally moved group to prefix | Move label to name; prefix is only for command paths |
| Command does not appear | Class is not scanned by Spring or command discovery not enabled in non-Boot app | Check component scan or @EnableCommand |
| A command is placed in the wrong group | Method has @Command(group = ...) overriding class-level group | Check group on the method |
| Old aliases disappeared | @CommandGroup has no alias attribute | Move aliases down to each method |
| Package-level group has no effect | @CommandGroup only targets classes | Move metadata to classes or methods |

## 14. Safe Migration Workflow

Follow this order to reduce the risk of unintended changes to the command contract:

1. Record the current full command names, help group labels, and aliases.
2. Identify whether the class uses the new @Command annotation model or legacy @ShellCommandGroup/@ShellMethod.
3. Separate the prefix from the group label; do not derive the prefix from the group name.
4. Replace class-level @Command with @CommandGroup(prefix, name, description).
5. Change method-level @Command(command = ...) to @Command(name = ...).
6. Move remaining metadata such as alias, hidden, and descriptions to methods.
7. For legacy package-level groups, split groups across classes or set group on methods.
8. Verify Spring component scanning and command registration.
9. Run help and help for each command to verify names, groups, and descriptions.
10. Smoke-test old commands using exact existing CLI syntax before releasing.

## 15. Testing After Migrating Command Grouping

A good test should verify both command paths and group metadata. Example with Spring Shell 4:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;
import org.springframework.test.context.ContextConfiguration;

@ShellTest
@ContextConfiguration(classes = SpringShellApplication.class)
class GitHubCommandsTests {

    @Autowired
    ShellTestClient client;

    @Test
    void executesCommandWithGroupPrefix() throws Exception {
        var screen = client.sendCommand("github auth login");

        ShellAssertions.assertThat(screen)
                .containsText("Logged in to GitHub.");
    }
}
~~~

Beyond execution tests, check help output to confirm both commands are listed under the GitHub Authentication Commands group. If you need to verify group metadata at the unit level, you can inspect the command registry after context startup; however, testing help output more closely reflects the user experience.

## 16. Practice Exercise

A Spring Shell 3.x application has the ProjectCommands class:

~~~java
@Command(command = "project admin", group = "Project Administration")
class ProjectCommands {

    @Command(command = "create")
    public String create() { return "created"; }

    @Command(command = "archive")
    public String archive() { return "archived"; }
}
~~~

Migrate it to Spring Shell 4.0.4 and perform the following:

1. Use @CommandGroup to preserve the prefix project admin and group name Project Administration.
2. Convert method commands to @Command(name = ...).
3. Add a separate description for each command.
4. Add a project audit command belonging to the Audit Commands group while still keeping the right prefix.
5. Verify help and project admin create/project admin archive.
6. Write a shell test confirming the old command paths still run.
7. Try removing prefix and explain the difference between help group names and command names.
8. If the old class had aliases, declare new aliases on each method and re-test.

Deliverables: before/after source, prefix/group/name mapping table, command execution tests, and help output after migration.

## 17. Pre-Completion Migration Checklist

- [ ] Identified old Spring Shell version and target 4.x version.
- [ ] If using @CommandGroup, target version is 4.0.2 or later.
- [ ] No @Command remains on classes in 4.x source code.
- [ ] Every command method uses @Command(name = ...).
- [ ] Old prefix migrated to @CommandGroup.prefix.
- [ ] Old group label migrated to @CommandGroup.name.
- [ ] Method-level group preserved or intentionally overridden.
- [ ] No duplicate prefix in method command names.
- [ ] Aliases, hidden, description, and other metadata reviewed individually.
- [ ] Legacy @ShellCommandGroup replaced with @CommandGroup or @Command(group = ...).
- [ ] Package-level grouping moved to classes or methods.
- [ ] Command classes are within component scan scope.
- [ ] Spring Boot 4 auto-scanning or @EnableCommand for non-Boot apps configured properly.
- [ ] Help output, command paths, and test execution all uphold the expected contract.

## References

- [Spring Shell — v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
- [Spring Shell 4.0.4 API — CommandGroup](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html)
- [Spring Shell 4.0.4 API — Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell 4.0.4 — Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [Spring Shell 3.3 — Annotation Command Registration](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/annotation.html)
- [Spring Shell 3.3 — Legacy Annotation Model](https://docs.spring.io/spring-shell/reference/3.3/commands/registration/legacyannotation.html)
- [Spring Shell 3.3 API — ShellCommandGroup](https://docs.spring.io/spring-shell/docs/3.3.0/api/org/springframework/shell/standard/ShellCommandGroup.html)
- [Spring Shell 4.0.4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)