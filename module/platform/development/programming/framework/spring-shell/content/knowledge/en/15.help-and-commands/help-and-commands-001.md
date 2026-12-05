# The help Command and Discovering Command Groups

In a command-line application, users often cannot remember every command name, option, argument, and invocation syntax. Spring Shell provides the built-in **help** command so users can self-discover the application's interface without opening external documentation.

Users can enter **help** to view the list of commands, enter **help COMMAND** to read detailed help, or append **--help** or **-h** after the command they want to explore. The list is organized into groups so users can recognize related features. Each command should have a short description and detailed help explaining how to use it.

This guide uses the Spring Shell 4.x command model. In the 4.x line, **@Command** marks a command method; **@CommandGroup** groups methods in the same class and can set a shared prefix. Distinguishing display groups from invocation prefixes is key to designing a discoverable CLI.

## 1. Three Ways to Discover Help

Spring Shell provides three common ways to learn about commands:

| Invocation | Purpose | When to use |
|---|---|---|
| **help** | Lists registered commands with short descriptions | When you do not yet know what features the application has |
| **help COMMAND** | Displays detailed usage instructions for a command | When you want to see syntax, options, arguments, and aliases |
| **COMMAND --help** or **COMMAND -h** | Opens help directly from the command you are exploring | When you know the command name but are unsure how to call it |

Example:

~~~text
help
help help
help version
version --help
version -h
~~~

The **help** command is a built-in command in Spring Shell. When entered by itself, the shell displays the list of commands managed by the registry along with a short description of each command. When a command name is passed, the detailed help describes what the command does, which parameters it accepts, their data types, and whether each parameter is required.

Starting in Spring Shell 4.0.4, **CommandHelpRenderer** generates shared detailed help output for both **help COMMAND** and the implicit **--help** option of a command. As a result, both ways of invoking help display the same structure.

## 2. Understanding the Structure of a Detailed Help Page

A detailed help page typically has the following sections:

| Section | Content |
|---|---|
| **NAME** | Command name and short description |
| **DESCRIPTION** | Longer instructions if the command declares help text |
| **SYNOPSIS** | Invocation syntax, options, and arguments |
| **OPTIONS** | Option names, data types, descriptions, and whether they are required |
| **ARGUMENTS** | Positional arguments, types, and descriptions |
| **ALIASES** | Alternative names for the command, if any |

Illustrative example:

~~~text
NAME
    export - Export data in the selected format

DESCRIPTION
    Export records within the specified date range.
    You can choose JSON or CSV format to integrate with other systems.

SYNOPSIS
    export --from LocalDate --to LocalDate [--format String]

OPTIONS
    --from LocalDate
        Start date, format yyyy-MM-dd
        [Required]

    --to LocalDate
        End date, format yyyy-MM-dd
        [Required]

    --format String
        Output format: json or csv
        [Optional]
~~~

This is an example of content layout; alignment and how required status is formatted may vary depending on the version's template. Users should read the synopsis first to see how to invoke the command, then check the description of each option and argument.

## 3. Writing Short Descriptions and Detailed Help for Commands

Spring Shell 4 provides two important attributes in **@Command**:

- **description**: short description, used in the command list.
- **help**: longer instructions, appearing in the DESCRIPTION section of detailed help.

Do not reuse the same long sentence for both. The description needs to be short so users can scan the list quickly; help can explain purpose, operation order, examples, and limitations.

~~~java
import java.time.LocalDate;

import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ExportCommands {

    @Command(
            name = "export",
            description = "Export data in the selected format.",
            help = """
                    Export records within the specified date range.
                    Use --from and --to in yyyy-MM-dd format.
                    Choose --format=json or --format=csv.

                    Example:
                    export --from=2026-01-01 --to=2026-01-31 --format=csv
                    """
    )
    public String export(
            @Option(longName = "from", required = true) LocalDate from,
            @Option(longName = "to", required = true) LocalDate to,
            @Option(longName = "format", defaultValue = "json") String format) {

        return "Exporting data from " + from + " to " + to
                + " in " + format + " format";
    }
}
~~~

Users can discover the command:

~~~text
help
help export
export --help
~~~

In the example, **description** quickly answers the question "what does this command do?". **help** further explains usage and provides a copyable example. Parameter annotations tell Spring Shell which options are required, which types are accepted, and what default values apply; help can rely on that metadata to render the synopsis and parameter list.

Useful help text should answer:

1. What task does the command perform?
2. What data must the user provide?
3. What is the input format?
4. Are there any default values?
5. Are there any side effects requiring confirmation or prerequisites that must be met?
6. Is there a complete invocation example?

## 4. Grouping Commands with @CommandGroup

When an application has many commands, a flat list makes it hard for users to find features. **@CommandGroup** gathers related commands into a single group. This annotation is placed on the class containing the command methods.

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(
        name = "User Management",
        prefix = "user",
        description = "Operations for managing user accounts."
)
class UserCommands {

    @Command(
            name = "list",
            description = "List users.",
            help = "Display the list of users. Can be filtered by status."
    )
    public String list(
            @Option(longName = "active-only", defaultValue = "true")
            boolean activeOnly) {
        return "User list, activeOnly=" + activeOnly;
    }

    @Command(
            name = "create",
            description = "Create a new user.",
            alias = {"add", "new"},
            help = "Create a new account from the provided username."
    )
    public String create(
            @Option(longName = "name", required = true) String name) {
        return "Created user " + name;
    }
}
~~~

In the example:

- **name** sets the group name displayed in help.
- **description** describes the scope of the group.
- **prefix** sets a shared prefix for command names.
- The **list** and **create** methods become the **user list** and **user create** commands.

Users can invoke:

~~~text
help
user list
user create --name=An
user add --name=An
user list --help
~~~

The aliases **add** and **new** are alternative names for the **user create** command. Detailed help can display aliases so users know all supported ways to invoke the command.

The help list can present groups in an illustrative layout like this:

~~~text
AVAILABLE COMMANDS

Built-In Commands
    help: Show help about available commands
    clear: Clear the terminal screen
    version: Show version info

User Management
    user list: List users
    user create: Create a new user
~~~

Group names help users scan by feature area; command names and short descriptions indicate the specific action within that group.

**@CommandGroup** is available since Spring Shell 4.0.2. In Spring Shell 4, **@Command** only marks methods; **@CommandGroup** marks the class and groups the command methods belonging to that class.

## 5. Distinguishing group and prefix

**Group** and **prefix** are often declared together, but they serve different purposes:

| Attribute | Effect | Impact on invocation syntax |
|---|---|---|
| **group** | Groups commands in the help list | Does not automatically add tokens to the command name |
| **prefix** | Prepends a prefix to the command name | Yes, the user must type the prefix |

Declaration example:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class StatusCommands {

    @Command(name = "status", group = "Operations")
    public String status() {
        return "System is running";
    }
}
~~~

The command is placed in the **Operations** group, yet its invocation name remains **status**.

Meanwhile:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(name = "Operations", prefix = "ops")
class OperationsCommands {

    @Command(name = "status", description = "Check system status.")
    public String status() {
        return "System is running";
    }
}
~~~

The command has the invocation name **ops status**. Prefix is part of the syntax, whereas group is an organizational label in help. If a method declares its own **group**, that value takes precedence for that command over the group name declared on the class; the group's prefix still remains the naming rule.

## 6. Using Global Prefix in Spring Shell 4.0.4

When you want a shared namespace for all annotation-declared commands, Spring Shell 4.0.4 adds the **spring.shell.command.prefix** configuration property:

~~~yaml
spring:
  shell:
    command:
      prefix: myapp
~~~

Suppose a class has:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class GeneralCommands {

    @Command(name = "status", description = "Check status.")
    public String status() {
        return "OK";
    }
}
~~~

The command can be invoked under the name **myapp status**. If the class also has **@CommandGroup(prefix = "user")**, the global prefix and group prefix are concatenated in order:

~~~text
myapp user list
~~~

The global prefix applies only to command methods declared via annotations. Built-in commands such as **help**, **clear**, **version** and **Command** beans registered via the programmatic model are not affected by this property.

Avoid choosing a global prefix that collides with built-in commands such as **help**, **clear**, **version**, **script**, **history**, **exit**, or **quit**. Doing so can make invoking built-in commands with arguments ambiguous against prefixed command names.

## 7. Organizing Commands with the Method-Level group Attribute

Not every command in a class has to belong to the same group. You can override the group for a specific method:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.CommandGroup;
import org.springframework.stereotype.Component;

@Component
@CommandGroup(name = "Administration", prefix = "admin")
class AdministrationCommands {

    @Command(
            name = "users",
            description = "Manage accounts.",
            group = "Identity Management"
    )
    public String users() {
        return "Account operations";
    }

    @Command(
            name = "health",
            description = "Check service health."
    )
    public String health() {
        return "All services are running";
    }
}
~~~

The **admin users** command appears in the **Identity Management** group. The **admin health** command uses the class-level **Administration** group. This allows a class to keep implementation-related methods together while help still organizes them from the user's perspective.

When deciding on groups, name them after the tasks users want to accomplish, such as **User Management**, **Deployment**, **Monitoring**, or **Reporting**. Avoid naming groups after technical package names or class names if those names do not help users understand the functionality.

## 8. Aliases Help Users Discover Alternative Invocations

Aliases allow a command to have multiple invocation names. In Spring Shell 4, the **alias** attribute of **@Command** accepts one or more names:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class ResourceCommands {

    @Command(
            name = "remove",
            description = "Remove a resource.",
            alias = {"delete", "rm"},
            help = "Remove a resource by identifier."
    )
    public String remove(@Option(longName = "id", required = true) String id) {
        return "Removed resource " + id;
    }
}
~~~

Users can invoke:

~~~text
remove --id=asset-10
delete --id=asset-10
rm --id=asset-10
~~~

Aliases should be short, memorable, and semantically equivalent to the primary name. Do not use aliases to create different behaviors for the same command. If behaviors differ, create separate commands so help describes them accurately.

Aliases are also helpful when renaming a command. You can keep the old name as an alias during a transition period, update help to announce the new name, and later remove the old alias according to your compatibility policy.

## 9. Hiding Commands from the Discovery List

The **hidden** attribute in **@Command** lets you mark a command so it does not appear in the standard help list:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class DiagnosticCommands {

    @Command(
            name = "debug-dump",
            description = "Export internal diagnostic information.",
            hidden = true
    )
    public String debugDump() {
        return "Diagnostic information";
    }
}
~~~

Hidden is suitable for support commands, diagnostic commands, or commands you do not yet want to promote widely. This only adjusts discoverability in the CLI interface. Hiding a command does not replace authentication and authorization; if a command can access or modify sensitive data, the service must still check permissions before execution.

Do not hide a regular command just because its help text is poorly written. Improve its description and help text so users can discover it themselves. Only hide commands when there is a clear UX or operational reason.

## 10. Command Discovery via Availability and Completion

Help and completion address two different needs:

- **help** tells users which commands exist, what they do, and their syntax.
- **completion** suggests the next token as the user types a command in the JLine-based interactive shell.
- **AvailabilityProvider** indicates whether a command can execute in the current state.

For example, a **download** command can be registered and shown in the help list, yet only execute after logging in. Help lets users know the command exists; availability explains the condition to run it; completion helps users enter command names and options faster.

Do not use hidden to represent an unavailable state if users need to know the command exists and why it cannot run yet. In that case, keep the command in the registry and use an availability provider to describe the condition.

## 11. Defining Help for Programmatically Built Commands

If an application registers commands using the programmatic model, **Command.Builder** also has attributes to supply metadata for help:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
class ReportCommandConfiguration {

    @Bean
    Command reportSummaryCommand() {
        return Command.builder()
                .name("report-summary")
                .group("Reporting")
                .description("Display a summary of reports.")
                .help("""
                        Display report counts by status.
                        This command does not modify data.
                        """)
                .aliases("rpt-summary")
                .execute(context -> "There are 12 pending reports");
    }
}
~~~

The command is registered in the registry and carries metadata for help to render. Therefore, whether using the annotation model or the programmatic model, provide complete names, groups, descriptions, and help instructions.

## 12. Organizing Help for Multi-Module Applications

A large CLI should be designed from the user's perspective. For example, a platform management application could divide groups as follows:

| Group | Suggested prefix | Example commands |
|---|---|---|
| User Management | **user** | **user list**, **user create**, **user disable** |
| Project Management | **project** | **project list**, **project create**, **project archive** |
| Deployment | **deploy** | **deploy start**, **deploy status**, **deploy rollback** |
| Monitoring | **monitor** | **monitor health**, **monitor metrics** |
| Reporting | **report** | **report generate**, **report export** |

Users can start with **help**, pick a group by task, read command descriptions, and then run **--help** to view parameters. A short prefix keeps syntax consistent; a clear group name makes the help list easy to scan.

Avoid creating too many tiny groups with only one command if they do not represent a distinct functional scope. Also avoid dumping every command into a generic group like **Other** or **General**. Each group should answer the question: what type of task does a user come here to accomplish?

## 13. Key Differences Between Spring Shell 3.x and 4.x

When migrating code from 3.x to 4.x, the way command groups are organized changes:

| Spring Shell 3.x | Spring Shell 4.x |
|---|---|
| **@Command** could be placed on a class to define group/prefix | Use **@CommandGroup** on the class |
| **@Command** could appear on both classes and methods in the legacy model | **@Command** marks command methods |
| Command customizations were split across multiple annotations | Attributes such as **description**, **help**, **group**, **alias**, and **hidden** live in **@Command** |
| Group and prefix could be declared with the legacy mechanism | **@CommandGroup(name, prefix)** groups methods and creates a namespace |

Migration example:

~~~java
// Legacy 3.x model
@Command(command = "github auth", group = "GitHub Authentication")
class GitHubCommands {

    @Command(command = "login")
    public void login() {
    }
}
~~~

~~~java
// 4.x model
@Component
@CommandGroup(name = "GitHub Authentication", prefix = "github auth")
class GitHubCommands {

    @Command(name = "login", description = "Log in to GitHub.")
    public void login() {
    }
}
~~~

When migrating, do not keep the class-level **@Command** annotation from the 3.x model. Move group metadata to **@CommandGroup** and keep **@Command** on each method.

Spring Shell 4.0.4 also fixes help-related bugs, including inconsistencies between **command --help** and **help command**, missing argument details, bracket rendering in synopsis, and help recognition when a command defines its own options. If your application is upgrading from an earlier 4.0.x release, re-check the help output after updating.

## 14. Common Mistakes When Designing Help

| Symptom | Cause | How to fix |
|---|---|---|
| Help list has too many commands | No groups or prefixes organized | Group commands by task using **@CommandGroup** |
| Users do not understand what a command does | Description is too short, vague, or empty | Write a description starting with a verb and stating the outcome |
| Detailed help lacks usage instructions | **help** attribute is not declared | Add purpose, syntax, and examples |
| Users enter invalid options | Help does not explain types and formats | Declare options clearly and add examples |
| Prefix is confused with group | Using group as if it changes the command name | Remember group only organizes help; prefix changes invocation syntax |
| Cannot invoke command after adding a prefix | Users still type the old name | Update examples and documentation to use the full name |
| Command is unexpectedly hidden | **hidden = true** was set | Check the command's metadata |
| Users use old aliases without knowing behavior | Aliases are undocumented or mean something different from the primary name | Only create equivalent aliases and verify them in help |
| Help and --help render differently on older versions | Bug in Spring Shell versions prior to 4.0.4 | Upgrade to the appropriate patch version and re-verify |
| Sensitive commands are merely hidden | Confusing hidden with authorization | Enforce permission checks in the application/domain service |

## 15. Testing Command Discoverability

Help is part of the product interface and should be tested like user-facing behavior:

1. **Command list:** run **help**, verify commands and descriptions appear in the right groups.
2. **Detailed help:** run **help COMMAND**, verify NAME, DESCRIPTION, SYNOPSIS, OPTIONS, ARGUMENTS, and ALIASES are accurate.
3. **Help option:** run **COMMAND --help** and **COMMAND -h**, verify output matches the help command.
4. **Command group:** verify the command belongs to the right group and the prefix is joined properly.
5. **Aliases:** invoke the command using its primary name and aliases, verify identical behavior.
6. **Hidden:** verify hidden commands do not appear in standard discovery listings; test permissions separately if the command has sensitive effects.
7. **Global prefix:** verify annotated commands receive the global prefix while built-in commands still use their default names.
8. **Parameter metadata:** check data types, required/optional status, default values, and descriptions.
9. **Without help text:** verify the command still displays the synopsis and required parameter metadata.
10. **Version upgrades:** compare output before and after updating Spring Shell, especially for commands with multiple arguments or options.

Have at least one integration test using **ShellTestClient** to actually execute help commands. Unit tests on command methods alone are not enough to verify that the renderer, registry, and metadata work together properly.

## 16. Discovery Workflow for CLI Users

A new user can familiarize themselves with the application in sequence:

1. Type **help** to see the feature groups.
2. Pick the group matching the task at hand.
3. Read short descriptions to find the right command.
4. Type **help COMMAND** or **COMMAND --help** to inspect the syntax.
5. Check required options, data types, and examples.
6. If needed, use documented aliases to invoke the command faster.
7. In the interactive JLine shell, press Tab to get command name and option suggestions.

A good CLI lets users find commands on their own without memorizing the entire command list. Clear groups, concise descriptions, detailed help, and consistent prefixes together create a self-discoverable interface.

## References

- [Spring Shell — Built-in Help](https://docs.spring.io/spring-shell/reference/commands/builtin/help.html) — the help command, command listing, detailed help, and using -h/--help.
- [Spring Shell — Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html) — groups, **@CommandGroup**, prefixes, and global command prefix.
- [Spring Shell 4.0.4 API — Command annotation](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html) — **description**, **help**, **group**, **alias**, and **hidden**.
- [Spring Shell 4.0.4 API — CommandGroup annotation](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/CommandGroup.html) — group name, group description, and prefix.
- [Spring Shell 4.0.4 API — CommandHelpRenderer](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandHelpRenderer.html) — shared detailed help structure for the help command and help option.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — changes from class-level **@Command** to **@CommandGroup**.
- [Spring Shell 4.0.4 Release Notes](https://github.com/spring-projects/spring-shell/releases/tag/v4.0.4) — global command prefix and help-related bug fixes.
