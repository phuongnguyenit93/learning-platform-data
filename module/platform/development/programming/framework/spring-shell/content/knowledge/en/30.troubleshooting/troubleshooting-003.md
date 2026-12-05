# Duplicate Commands, Prefixes, or Groups Causing Ambiguity

When a Spring Shell application has many feature areas, commands are often split across classes, each with a prefix and a help display group. While this organization makes commands easier to find, it can also introduce confusing bugs: two methods registering the same name, one command's alias colliding with another command's primary name, a global prefix duplicating a group prefix, or developers mistaking a help group name for part of the command path.

To diagnose accurately, separate three concepts: the command name used for routing, the alias as an alternate trigger, and the group used solely to organize help output. This guide targets Spring Shell 4.0.4, which supports both group-level prefixes and a global command prefix.

## 1. Distinguishing Command Name, Alias, Prefix, and Group

These four concepts play distinct roles:

| Element | Role | Participates in Routing? |
|---|---|---|
| Command name | Primary name typed by users to invoke the command | Yes |
| Alias | Alternate name for a command | Yes |
| Prefix | Leading segment prepended to a command name to form a namespace | Yes |
| Group | Label grouping commands in help and command listings | No |

Example:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;

@CommandGroup(
        prefix = "customer",
        name = "Customer Management",
        description = "Manage customers")
class CustomerCommands {

    @Command(name = "list", description = "List customers")
    public String list() {
        return "Customer list";
    }

    @Command(name = "show", description = "View customer information")
    public String show() {
        return "Customer information";
    }
}
~~~

The command names after applying the prefix are:

~~~text
customer list
customer show
~~~

Both commands belong to the Customer Management group. Users type customer list to run the command; they do not type Customer Management list.

In Spring Shell 4.0.4, @CommandGroup marks a class as a command group and has three attributes: prefix, name, and description. This annotation was introduced in 4.0.2. @Command(group = "...") on a method can override the class's default group.

## 2. Common Types of Collisions

Ambiguity errors can be grouped into the following categories:

| Collision Type | Example | Symptom |
|---|---|---|
| Duplicate primary name | Two commands both named customer list | One command is not registered as expected or the registry reports an error |
| Alias collides with primary name | Alias ls of command A matches primary name ls of command B | Same trigger without a clear target command |
| Alias collides with alias | Two commands both declare alias c-list | Alias may resolve unpredictably or leave configuration inconsistent |
| Duplicated prefix | Global prefix app, group prefix app, command customer list | Users must type app app customer list |
| Prefix not applied | Class has a group name but no prefix | Help displays the right group, but command path lacks the expected namespace |
| Confusing group with prefix | Setting only group = Customer and expecting command customer list | Help is grouped, but the command keeps its old name |
| Registered twice | One command via @Command and one Command bean with the same name | Registry receives multiple definition sources for the same command |
| Unintended group override | Method declares a different group from @CommandGroup.name | Command appears under another group in help |

Identify which category the issue belongs to before renaming anything. Changing a group label does not fix a command name conflict; adding a prefix does not resolve two colliding aliases if they remain identical after namespacing.

## 3. Understanding Prefix Composition Rules in Spring Shell 4.0.4

Spring Shell 4.0.4 supports two places to declare a prefix:

1. Global prefix via property spring.shell.command.prefix.
2. Class-level prefix via @CommandGroup(prefix = "...").

Command names are composed in this order:

~~~text
global prefix -> command group prefix -> command name
~~~

Configuration example:

~~~yaml
spring:
  shell:
    command:
      prefix: acme
~~~

And the command class:

~~~java
@CommandGroup(prefix = "customer", name = "Customer Management")
class CustomerCommands {

    @Command(name = "list")
    public String list() {
        return "Customer list";
    }
}
~~~

The resulting command name is:

~~~text
acme customer list
~~~

The table below illustrates the combinations:

| Global prefix | Group prefix | Command name | Invoked Name |
|---|---|---|---|
| acme | customer | list | acme customer list |
| acme | empty | customer list | acme customer list |
| empty | customer | list | customer list |
| empty | empty | customer list | customer list |

The global prefix was added in Spring Shell 4.0.4. It applies to user commands declared with @Command; built-in commands such as help, clear, and version remain unchanged. If you register commands via Command.Builder, declare the full name in the builder and verify the behavior of that registration path rather than assuming the global prefix is automatically applied.

## 4. Duplicated Prefixes Caused by Repeating the Same Segment

A common mistake is placing the same token in the global prefix, group prefix, and command name:

~~~yaml
spring:
  shell:
    command:
      prefix: app
~~~

~~~java
@CommandGroup(prefix = "app", name = "Application Commands")
class ApplicationCommands {

    @Command(name = "app status")
    public String status() {
        return "OK";
    }
}
~~~

This configuration produces a command path with repeated segments:

~~~text
app app app status
~~~

Let each level own only one segment:

~~~yaml
spring:
  shell:
    command:
      prefix: app
~~~

~~~java
@CommandGroup(prefix = "system", name = "System Commands")
class SystemCommands {

    @Command(name = "status")
    public String status() {
        return "OK";
    }
}
~~~

Result:

~~~text
app system status
~~~

When diagnosing duplicated prefixes, check in order:

1. The spring.shell.command.prefix property across all active configuration sources.
2. @CommandGroup(prefix = ...) on the command class.
3. @Command(name = ...) on the method.
4. Commands built programmatically with Command.Builder.name(...).
5. Profiles or environment variables that may override default properties.

Do not inspect only application.yml; the property can come from profiles, environment variables, system properties, or launch arguments.

## 5. Two Classes Sharing a Prefix Is Not Necessarily an Error

Sharing a prefix is a normal way to share a namespace. For example:

~~~java
@CommandGroup(prefix = "customer", name = "Customer Queries")
class CustomerQueryCommands {

    @Command(name = "list")
    public String list() {
        return "Customer list";
    }

    @Command(name = "show")
    public String show() {
        return "Customer details";
    }
}
~~~

~~~java
@CommandGroup(prefix = "customer", name = "Customer Reports")
class CustomerReportCommands {

    @Command(name = "report")
    public String report() {
        return "Customer report";
    }
}
~~~

The command names are:

~~~text
customer list
customer show
customer report
~~~

They do not collide. Two classes using the same customer prefix do not conflict as long as the remaining command names differ.

A collision occurs when two definitions yield the same final command name. For instance, if the second class also declares @Command(name = "list"), both produce customer list. Different group labels do not make two command names distinct.

## 6. Group Names Are Not Namespaces

Two classes can use the same group name so their commands appear under one help section:

~~~java
@CommandGroup(prefix = "customer", name = "Customer Commands")
class CustomerQueryCommands {
    @Command(name = "list")
    public String list() {
        return "List";
    }
}
~~~

~~~java
@CommandGroup(prefix = "customer", name = "Customer Commands")
class CustomerMaintenanceCommands {
    @Command(name = "archive")
    public String archive() {
        return "Archived";
    }
}
~~~

Resulting commands:

~~~text
customer list
customer archive
~~~

Both are grouped under the label Customer Commands. This is expected behavior.

If two classes share a group name but use different prefixes, they can still appear in the same help section with different command paths. A group is purely display metadata.

Example:

~~~java
@CommandGroup(prefix = "customer", name = "Administration")
class CustomerCommands { /* ... */ }

@CommandGroup(prefix = "account", name = "Administration")
class AccountCommands { /* ... */ }
~~~

Do not change a group name just to fix command invocation errors. Fix the prefix or command name if the path collides.

## 7. Method-Level Group Can Override the Class Group

A single command can be moved to its own display group using group on the method:

~~~java
@CommandGroup(prefix = "customer", name = "Customer Commands")
class CustomerCommands {

    @Command(name = "list")
    public String list() {
        return "List";
    }

    @Command(
            name = "export",
            group = "Data Export",
            description = "Export customer data")
    public String export() {
        return "Data exported";
    }
}
~~~

customer list belongs to Customer Commands; customer export belongs to Data Export. The prefix remains customer.

If a command appears in an unexpected help group, check group on the method first. Changing @CommandGroup.name will not override an explicit group declared at the method level.

## 8. Primary Names and Aliases Need Clear Namespacing

An alias is an alternate name for invoking a command. In Spring Shell 4.0.4, aliases are declared on the @Command method or via the programmatic command API.

Example:

~~~java
@CommandGroup(prefix = "customer", name = "Customer Commands")
class CustomerCommands {

    @Command(name = "list", alias = {"cl", "customers"})
    public String list() {
        return "Customer list";
    }

    @Command(name = "show")
    public String show() {
        return "Customer details";
    }
}
~~~

The primary name is customer list; the declared aliases serve as alternate names in the command metadata. Use short, memorable aliases with a consistent convention. When prefixes are applied at multiple levels, verify the effective name and aliases via the registry rather than guessing how they combine.

Avoid assigning the same alias to two different commands:

~~~java
@Command(name = "list", alias = "ls")
public String listCustomers() {
    return "Customer list";
}

@Command(name = "list-users", alias = "ls")
public String listUsers() {
    return "User list";
}
~~~

Both commands declare the alias ls. Users cannot be certain which action that alias triggers. Rename one alias to something distinct, such as customer-ls and user-ls.

Also avoid aliases that collide with another command's primary name. Treat primary names and all aliases as a single trigger space that must be governed consistently.

## 9. Name Collisions Between Annotated and Programmatic Commands

Spring Shell 4 supports both registration styles:

- Annotation model: @Command methods inside Spring beans.
- Programmatic model: beans of type Command, typically created with Command.Builder.

CommandRegistry is populated automatically by Spring from commands present in the application context. Therefore, the same command can accidentally be declared twice from two different sources.

Example:

~~~java
@Component
class CustomerCommands {

    @Command(name = "customer list")
    public String list() {
        return "Customer list";
    }
}
~~~

~~~java
@Configuration
class CustomerCommandConfiguration {

    @Bean
    Command customerListCommand() {
        return Command.builder()
                .name("customer list")
                .execute(context -> {
                    context.outputWriter().println("Customer list");
                    return ExitStatus.OK;
                });
    }
}
~~~

Both declare the name customer list. Keep only one registration source for that command, or give them distinct names if they are genuinely different operations.

When investigating, search for both @Command methods and beans returning Command. Do not check only the annotated command package.

## 10. Using CommandRegistry to Inspect Registered Command Names

CommandRegistry exposes useful APIs:

| API | Purpose |
|---|---|
| getCommands() | Retrieve the set of registered commands |
| getCommandByName(name) | Look up a command by primary name |
| getCommandByAlias(name) | Look up a command by alias |
| getCommandsByPrefix(prefix) | List commands matching a prefix |
| registerCommand(command) | Register a command at runtime |
| unregisterCommand(command) | Unregister a command at runtime |

The Javadoc states that a command is uniquely identified by its name. When troubleshooting, inspect the registered names rather than reading source annotations alone.

Example diagnostic component to print registered commands in development environments:

~~~java
import java.util.Comparator;

import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;

@Configuration
class CommandDiagnosticsConfiguration {

    @Bean
    ApplicationRunner listRegisteredCommands(CommandRegistry registry) {
        return args -> registry.getCommands().stream()
                .sorted(Comparator.comparing(Command::getName))
                .forEach(command -> System.out.printf(
                        "name=%s aliases=%s group=%s%n",
                        command.getName(),
                        command.getAliases(),
                        command.getGroup()));
    }
}
~~~

Enable this diagnostic component only in development or test profiles. Command names and aliases are usually static metadata, so there is no need to log them on every production startup unless operationally required.

Inspecting a specific command:

~~~java
Command command = registry.getCommandByName("customer list");
Command aliasTarget = registry.getCommandByAlias("cl");

if (command == null) {
    throw new IllegalStateException("customer list not found");
}

if (aliasTarget != command) {
    throw new IllegalStateException("Alias cl does not point to customer list");
}
~~~

Inspecting commands under a prefix:

~~~java
registry.getCommandsByPrefix("customer")
        .forEach(command -> System.out.println(command.getName()));
~~~

## 11. Writing Automated Tests for Name and Alias Collisions

The registry lets you verify which commands were registered. You can add a check to detect trigger collisions across primary names and aliases:

~~~java
import java.util.HashMap;
import java.util.Map;

import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;

static void assertNoTriggerCollisions(CommandRegistry registry) {
    Map<String, String> ownerByTrigger = new HashMap<>();

    for (Command command : registry.getCommands()) {
        claim(ownerByTrigger, command.getName(), command.getName());

        for (String alias : command.getAliases()) {
            claim(ownerByTrigger, alias, command.getName());
        }
    }
}

private static void claim(
        Map<String, String> ownerByTrigger,
        String trigger,
        String commandName) {

    String previousOwner = ownerByTrigger.putIfAbsent(trigger, commandName);

    if (previousOwner != null) {
        throw new IllegalStateException(
                "Trigger '" + trigger + "' is declared multiple times: "
                        + previousOwner + " and " + commandName);
    }
}
~~~

This check treats primary names and aliases as one shared trigger space. It detects alias-to-alias collisions, alias-to-primary-name collisions, and duplicate aliases within registered metadata.

To catch cases where a primary command was dropped due to a conflict before tests inspect the registry, assert the expected set of names:

~~~java
assertThat(registry.getCommands())
        .extracting(Command::getName)
        .containsExactlyInAnyOrder(
                "customer list",
                "customer show",
                "customer admin list");
~~~

CommandRegistry only exposes the final set of commands in the registry. Testing against an explicit list of expected names catches cases where a planned command is missing after registration.

## 12. Checking Global Prefix and Group Prefix in Configuration

If the application uses a global prefix, verify its actual value in the running environment:

~~~yaml
spring:
  shell:
    command:
      prefix: acme
~~~

If the production profile overrides it to prod, command paths will differ from local runs:

~~~yaml
# application-prod.yml
spring:
  shell:
    command:
      prefix: prod
~~~

A frequent mistake is documenting acme customer list for users while the active profile generates prod customer list.

Verification steps:

1. Identify the active profile.
2. Check spring.shell.command.prefix in profile-specific files.
3. Check the environment variable SPRING_SHELL_COMMAND_PREFIX.
4. Check @CommandGroup.prefix.
5. Retrieve final names via CommandRegistry.getCommands().

Do not assume the prefix in the default config file is the effective one. Spring Boot can load properties from multiple sources and apply precedence-based overrides.

## 13. Distinguishing Command Naming Errors from Component Scan Failures

Not every missing command is caused by a name collision. If the class holding @Command methods is not in the Spring application context or is excluded from component scanning, the command will not be registered.

Spring Shell 4 requires classes with @Command methods to be Spring beans. In Spring Boot, auto-configuration handles command registration. In non-Boot applications, configure @EnableCommand.

Example:

~~~java
import org.springframework.stereotype.Component;
import org.springframework.shell.core.command.annotation.Command;

@Component
class CustomerCommands {

    @Command(name = "customer list")
    public String list() {
        return "Customer list";
    }
}
~~~

If this package is excluded by @ComponentScan(excludeFilters = ...), the command will be absent from the registry. Confirm the bean exists and check registry.getCommandByName(...) before renaming commands.

## 14. Avoiding Built-in Names for Custom Commands

Spring Shell provides standard commands such as help, clear, version, script, and history/quit-related commands depending on configuration.

Do not give application commands or aliases the same names as built-in commands. When users type help, they expect standard help functionality—not an unrelated business command that happens to share the name.

If you need domain-specific guidance, use an explicit namespace:

~~~java
@Command(name = "customer help", description = "Help for customer operations")
public String customerHelp() {
    return "Customer management guide";
}
~~~

Do not rename built-in commands just to work around a colliding custom command. Give your application command a distinct name.

## 15. Ambiguity from Overly Similar Command Paths

Even when command names do not strictly collide, overly similar structures easily cause users to pick the wrong one:

~~~text
customer list
customer-list
customers list
customer ls
~~~

These names mean nearly the same thing without following a single convention. Choose one consistent structure:

~~~text
customer list
customer show
customer create
customer update
customer delete
~~~

Naming guidelines:

- Use nouns for namespaces and verbs for actions.
- Stick to one word-separation style.
- Avoid creating multiple commands differing by a single character.
- Use aliases for backward compatibility, not as primary names for new commands.
- Keep command names short yet clear enough to distinguish functionality.

## 16. Ambiguity Across Command Paths, Options, and Positional Arguments

Spring Shell parses command names, subcommand names, options, and arguments using its own syntax rules. Options and arguments can appear in multiple orders; arguments are positional, whereas options are named.

Example:

~~~text
customer import --file customers.csv
customer import customers.csv
~~~

These two invocations may correspond to different input declarations. If a command has many positional arguments or multiple subcommands, users can easily confuse which tokens belong to the command path and which are input data.

Prefer named options for important inputs:

~~~text
customer import --file customers.csv --mode replace
~~~

Rather than requiring users to remember order:

~~~text
customer import customers.csv replace
~~~

Spring Shell 4 supports options in the forms --key=value, --key value, -k=value, and -k value. Short options cannot be bundled like -abc. Run help <command> to inspect each command's SYNOPSIS and option/argument list.

## 17. How to Diagnose a Specific Command Failure

When a user reports that customer list fails to run or runs the wrong command, follow these steps in order:

1. Record the exact command line they typed, including quotes and options.
2. Run help to inspect available command names and groups.
3. Run help customer list to inspect help for that specific command.
4. Check the global prefix in the environment and active profiles.
5. Check @CommandGroup.prefix on the class.
6. Check @Command.name and aliases on the method.
7. Check programmatic commands registered via Command.Builder.
8. Inspect CommandRegistry.getCommandByName, getCommandByAlias, and getCommandsByPrefix.
9. Check component scanning and @EnableCommand if the command is absent from the registry.
10. Write a test verifying the command name, aliases, and output after fixing.

Do not change prefix, command name, and group name simultaneously before identifying which field caused the issue. Fix one cause, rerun the command, and inspect help output to verify whether that change solved the problem.

## 18. Symptom and Resolution Matrix

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Command does not appear in help | Bean not scanned or command not registered | Check Spring bean, component scan, and @EnableCommand |
| Two commands share the same name | Two methods or two registration sources produce the same command name | Rename prefix/command or remove one duplicate definition |
| Alias invokes the wrong command | Alias collides with another alias or primary name | Make aliases unique and check the registry |
| Command requires a repeated prefix | Global prefix, group prefix, and method name contain the same segment | Declare each segment at only one level |
| Help displays the wrong group | Method-level group overrides the class group | Check @Command(group = ...) |
| Two help groups share the same name | Commands intentionally share a label or have a misconfigured group | Verify grouping intent; identical groups do not mean duplicate commands |
| Similar command names cause wrong selection | Inconsistent naming conventions | Standardize namespaces and verbs |
| Command runs locally but not in production | Different active profiles or global prefix | Check effective properties and production command registry |
| Annotated and programmatic commands conflict | Same feature registered from two sources | Keep one source or assign distinct names |
| Command is in registry but cannot run | Availability or option/argument parsing failure | Check availability, help, options, and arguments |

## 19. Practice Exercise

An application has commands for managing customers and users. After adding a global prefix, several commands stopped running as expected.

Current configuration:

~~~yaml
spring:
  shell:
    command:
      prefix: acme
~~~

Two command classes:

~~~java
@CommandGroup(prefix = "customer", name = "Customer Commands")
class CustomerCommands {

    @Command(name = "list", alias = "ls")
    public String list() {
        return "Customers";
    }
}

@CommandGroup(prefix = "customer", name = "Customer Admin")
class CustomerAdminCommands {

    @Command(name = "list", alias = "ls")
    public String list() {
        return "Customer administration";
    }
}
~~~

Complete the following tasks:

1. Determine the final command paths after applying the global prefix and group prefix.
2. Identify the collision between the two command names.
3. Identify the alias collision.
4. Keep the acme customer namespace for query operations.
5. Change the administration namespace to acme customer admin.
6. Assign distinct aliases to each command.
7. Confirm that group names affect only help output.
8. Use CommandRegistry to inspect primary names, aliases, and prefixes.
9. Write tests confirming both commands appear and execute properly.
10. Inspect help output to ensure each command sits under its expected group.

Deliverables: before/after command name table, two updated classes, global prefix configuration, registry tests, and help output after the fix.

## 20. Checklist Before Releasing a New Command

- [ ] Each command has a unique primary name.
- [ ] Aliases do not collide with any other command's primary name.
- [ ] Aliases do not collide with any other command's aliases.
- [ ] Global prefix has been verified in the running profile.
- [ ] Group prefix does not duplicate the global prefix.
- [ ] Method command name does not repeat declared prefixes.
- [ ] @CommandGroup.name and @Command.group are used solely to organize help.
- [ ] Any method-level group override is intentional.
- [ ] No built-in names are used for custom commands.
- [ ] Annotated commands and programmatic registrations do not overlap.
- [ ] Command class is a Spring bean and within component scan scope.
- [ ] Registry contains all expected commands.
- [ ] Tests verify primary names, aliases, and command paths.
- [ ] Help output reflects the intended groups and descriptions.
- [ ] Options and positional arguments are clearly designed.

## References

- [Spring Shell 4.0.4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.0.4 — Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [Spring Shell 4.0.4 — Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell 4.0.4 API — CommandRegistry](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandRegistry.html)
- [Spring Shell 4.0.4 API — Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html)
- [Spring Shell 4.0.4 API — CommandGroup](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html)
- [Spring Shell 4.0.4 API — @Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell 4.0.4 Release Notes](https://github.com/spring-projects/spring-shell/releases)
- [Spring Shell PR #1360 — Global command prefix](https://github.com/spring-projects/spring-shell/pull/1360)