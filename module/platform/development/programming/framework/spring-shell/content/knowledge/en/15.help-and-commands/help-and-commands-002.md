# Single-Command Help with Syntax, Parameters, and Examples

An easy-to-use CLI needs to explain how each command is invoked. Users must know the command name, which arguments to pass, which options are required, what default values apply, and a working invocation example. Spring Shell provides the `help` command to list commands and view detailed instructions; each command can also declare its own description and help text.

In Spring Shell 4.x, there are three ways to discover this information:

- Type `help` to see the list of commands and short descriptions.
- Type `help <command>` to see the command's syntax, parameters, and metadata.
- Type `<command> --help` or `<command> -h` to view the short help text declared for the command.

This lesson walks through writing clear help text, declaring metadata for arguments and options, adding usage examples, and verifying the output directly in the shell.

## 1. Three Levels of Help in Spring Shell

Each level of help answers a different question:

| Invocation | Content | When to use |
|---|---|---|
| `help` | List of commands, command groups, and short descriptions | When the user does not yet know what the application supports |
| `help user create` | Command name, synopsis, arguments, options, data types, required status, and parameter descriptions | When the user knows the command but is unsure how to pass inputs |
| `user create --help` or `user create -h` | The command's short help string | When the user wants quick instructions right on the command they plan to run |

Example list output:

~~~text
shell:> help

AVAILABLE COMMANDS

User Management
    user create: Create a user account
    user disable: Disable a user account

Built-In Commands
    help: Show help about available commands
    version: Show version information
~~~

Example of viewing details for a single command:

~~~text
shell:> help user create

NAME
    user create - Create a user account

SYNOPSIS
    user create <username> --email String [--role String]

OPTIONS
    --email String
        Email address of the new user.
        [Mandatory]

    --role or -r String
        Role assigned to the user.
        [Optional, default = reader]
~~~

Actual output depends on command metadata and the Spring Shell version. Treat the example above as an illustrative shape to understand the structure, not a fixed output across every application.

## 2. Declaring Short Descriptions and Custom Help with @Command

For commands declared via annotations, two key attributes are:

- `description`: short description used in the command list.
- `help`: short custom instructions for the command, displayed when calling `<command> --help` or `<command> -h`.

Example:

~~~java
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class UserCommands {

    @Command(
            name = "user list",
            description = "List user accounts",
            help = "List user accounts. Example: user list --status=active"
    )
    public String list() {
        return "User accounts list";
    }
}
~~~

When typing `help`, the user sees the description `List user accounts`. When typing `user list --help`, Spring Shell displays the declared help string.

Write `description` as a short sentence stating the action and target. The `help` section should clarify usage, important notes, and one or two copyable examples. Do not repeat the same long paragraph in both attributes.

## 3. Declaring Descriptions for Each Argument and Option

`help <command>` can present syntax and parameter metadata because Spring Shell reads information from the method's annotations.

For arguments, use `@Argument`:

- `index` specifies the position, starting at 0.
- `description` explains the meaning of the value.
- `defaultValue` describes the default value if the user omits the argument.

For options, use `@Option`:

- `longName` is the long name, without the `--` prefix.
- `shortName` is the short-name character, without the `-` prefix.
- `description` explains the option's purpose.
- `required` marks an option as mandatory.
- `defaultValue` declares the value used when the user does not pass the option.

Example:

~~~java
@Command(name = "user create", description = "Create a user account")
public String create(
        @Argument(
                index = 0,
                description = "Login name of the new user"
        )
        String username,
        @Option(
                longName = "email",
                description = "Email address of the new user",
                required = true
        )
        String email,
        @Option(
                shortName = 'r',
                longName = "role",
                description = "Role assigned to the user",
                defaultValue = "reader"
        )
        String role) {
    return "Created " + username + " with role " + role;
}
~~~

When the user runs `help user create`, Spring Shell can pull these descriptions to display arguments and options. If parameters lack descriptions, help becomes much less useful; describe them in terms familiar to CLI users rather than Java variable names.

## 4. Complete Example: User Creation Command

A real-world command should provide enough metadata for users to know:

- The command name and purpose.
- Which argument identifies the account to create.
- Which options are required and which have defaults.
- The syntax for passing values.
- One simple example and one example using an optional option.

~~~java
import org.springframework.shell.core.command.annotation.Argument;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.shell.core.command.annotation.Option;
import org.springframework.stereotype.Component;

@Component
class UserCommands {

    @Command(
            name = "user create",
            group = "User Management",
            description = "Create a user account",
            help = "Create a user account.\n"
                    + "Usage: user create <username> --email=<email> "
                    + "[--role=<role>]\n"
                    + "Example: user create linh --email=linh@example.com\n"
                    + "Example: user create minh --email=minh@example.com "
                    + "--role=admin"
    )
    public String create(
            @Argument(
                    index = 0,
                    description = "Login name of the new user"
            )
            String username,
            @Option(
                    longName = "email",
                    description = "Email address of the new user",
                    required = true
            )
            String email,
            @Option(
                    shortName = 'r',
                    longName = "role",
                    description = "Role assigned to the user",
                    defaultValue = "reader"
            )
            String role) {

        return "Created user " + username
                + " with email " + email
                + " and role " + role;
    }
}
~~~

Valid invocations:

~~~text
user create linh --email=linh@example.com
user create minh --email=minh@example.com --role=admin
user create minh --email=minh@example.com -r=admin
~~~

If `--role` is omitted, the command uses `reader`. If `--email` is omitted, Spring Shell rejects the call because the option is marked as required. The help text should accurately reflect these rules.

## 5. Writing Readable Usage Syntax

A Usage line typically combines the command name, positional arguments, and named options. You can use the following notation conventions in help text:

| Notation | Meaning |
|---|---|
| `<username>` | Required positional value |
| `[--role=<role>]` | Optional option |
| `--email=<email>` | Required option |
| `<source> <destination>` | Two arguments in order |
| `--format=<csv\|json>` | Option accepting one of the listed values |

Example:

~~~text
Usage: report export <period> --output=<file> [--format=<csv|json>]
~~~

Read the syntax as follows:

- The user must invoke the `report export` command.
- The `period` argument must be passed.
- The `--output` option must be passed.
- `--format` may be omitted; if omitted, the application uses the declared default.

When writing Usage manually inside the `help` attribute, keep it consistent with `@Argument` and `@Option` metadata. If option names or required flags change in code, update the help text and examples at the same time.

## 6. Distinguishing description, help, and Parameter Metadata

These three sources of information complement each other:

| Where declared | Goal | What to put there |
|---|---|---|
| `@Command(description = ...)` | Help identify the command in lists | One short sentence describing the action |
| `@Command(help = ...)` | Short guidance when calling `-h` or `--help` | Usage, caveats, and examples |
| `@Argument` / `@Option` | Describe syntax and each parameter in detailed command help | Meaning, type, required status, default |

Do not use `description` to hold full-length documentation. Conversely, avoid making `help` merely repeat the exact same `description` sentence without syntax or examples.

## 7. Grouping Commands to Make Help Lists Easy to Scan

When an application has many commands, placing them into functional groups makes the `help` list easier to scan. With annotations, use the `group` attribute:

~~~java
@Command(
        name = "user disable",
        group = "User Management",
        description = "Disable a user account"
)
public String disable(
        @Argument(index = 0, description = "Login name") String username) {
    return "Disabled " + username;
}
~~~

With programmatic commands, you can set the group via `Command.Builder.group(String)`:

~~~java
@Bean
Command healthCommand() {
    return Command.builder()
            .name("system health")
            .group("System Operations")
            .description("Show system health")
            .execute(context ->
                    context.outputWriter().println("System is healthy."))
            .build();
}
~~~

Related commands should share consistent group names, such as `User Management`, `System Operations`, or `Report Management`. Avoid creating too many single-command groups if they do not help users orient themselves.

## 8. Aliases and Hidden Commands

`alias` lets you provide alternative names. Aliases should be short, memorable, and must not alter the meaning of the command:

~~~java
@Command(
        name = "user list",
        alias = "users",
        description = "List user accounts"
)
public String list() {
    return "User accounts list";
}
~~~

When using aliases, document them in help if users need to know about them. The primary command name should still appear clearly in Usage.

The `hidden = true` attribute removes a command from the regular help listing. Use it for internal commands or operational support commands that general users do not need to discover. A hidden command is not a security mechanism; if a user knows the name and can invoke it, the application must still enforce authorization in the service layer.

## 9. Help for Programmatic Commands Built with Command.Builder

If a command is registered as a `Command` bean, you can provide its description, group, and help string via the builder:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
class SystemCommands {

    @Bean
    Command statusCommand() {
        return Command.builder()
                .name("system status")
                .group("System Operations")
                .description("Show current system status")
                .help("Show current system status.\n"
                        + "Usage: system status\n"
                        + "Example: system status")
                .execute(context -> {
                    context.outputWriter().println("System is healthy.");
                })
                .build();
    }
}
~~~

In the programmatic model, `.description(...)` and `.help(...)` play the same roles as the corresponding attributes on `@Command`. If the command has parameters, also declare argument and option metadata in the builder so detailed help can describe the syntax.

## 10. Pre-Release Help Verification Checklist

For each command, verify in sequence:

1. Type `help` and confirm the command appears in the appropriate group.
2. Check that the short description accurately explains the action.
3. Type `help <command>` and confirm the synopsis reflects arguments, options, and order.
4. Check that each parameter has the right description, type, required status, and default value.
5. Type `<command> --help` and `<command> -h` to inspect the short help text.
6. Copy each example from help and run it with valid inputs.
7. Test omitting a required option and omitting an option with a default to verify that error messages match the documentation.
8. Check aliases and hidden status if the command uses those attributes.

Example for the user creation command:

~~~text
help user create
user create --help
user create -h
user create linh --email=linh@example.com
~~~

In automated tests, use `ShellTestClient` to send help commands and assert key parts of the output. You can assert the command name, required options, descriptions, and examples. Assert meaningful content rather than comparing the entire output string if templates or spacing may change.

Example testing both help levels of the `user create` command:

~~~java
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.context.annotation.ContextConfiguration;
import org.springframework.shell.test.ShellAssertions;
import org.springframework.shell.test.ShellScreen;
import org.springframework.shell.test.ShellTestClient;
import org.springframework.shell.test.autoconfigure.ShellTest;

@ShellTest
@ContextConfiguration(classes = UserCommands.class)
class UserCommandsHelpTests {

    @Autowired
    ShellTestClient client;

    @Test
    void showsCommandSyntaxAndParameterDescriptions() throws Exception {
        ShellScreen screen = client.sendCommand("help user create");

        ShellAssertions.assertThat(screen)
                .containsText("user create")
                .containsText("--email")
                .containsText("Email address of the new user")
                .containsText("--role");
    }

    @Test
    void showsUsageAndExamplesFromCommandHelp() throws Exception {
        ShellScreen screen = client.sendCommand("user create --help");

        ShellAssertions.assertThat(screen)
                .containsText("Usage: user create")
                .containsText("Example: user create linh");
    }
}
~~~

Both tests verify both the parameter metadata generated by Spring Shell and the example content supplied by the application. If the application uses a custom help template, assert key informational sections rather than relying on exact whitespace or alignment.

## 11. Common Mistakes

| Symptom | Cause | How to fix |
|---|---|---|
| Command exists in the app but is missing from `help` | Command is marked hidden or not registered | Check `hidden` and command registration configuration |
| List shows only command names without descriptions | `description` is not declared | Add a short description to `@Command` or the builder |
| `help <command>` is missing parameter details | Missing metadata or descriptions on arguments/options | Declare `@Argument`, `@Option`, and clear descriptions |
| Usage does not match actual invocation syntax | Help string was written manually and not updated after changing parameters | Reconcile Usage with command metadata |
| Examples in help fail when run | Example uses a wrong option name, missing value, or missing argument | Run every example before releasing |
| `--help` does not display expected content | `help` attribute is empty or the command customizes help handling | Declare the help string and check the registration model |
| Command list is too long | Commands are not grouped by functionality | Use the `group` attribute with consistent group names |
| Users assume hidden commands are protected | Confusing hidden with authorization | Enforce execution permissions in the service layer |

## 12. Hands-on Exercise

Create a `report export` command with these requirements:

- Argument index 0: reporting period, for example `monthly` or `quarterly`.
- Option `--output`, required: output file path.
- Option `--format`, short name `-f`, default `csv`; accepts only `csv` or `json`.
- Command group: `Report Management`.
- Description: one short sentence describing the report export feature.
- Help string: includes Usage, an explanation of format, and at least two examples.

Try these commands:

~~~text
help
help report export
report export --help
report export quarterly --output=reports/q2.csv
report export monthly --output=reports/month.json --format=json
~~~

After completing, self-check:

1. Does the command appear in the right group?
2. Does the synopsis display the reporting period and the output option?
3. Does help indicate that the default format is csv?
4. Can the examples be copied and executed cleanly?
5. When output is missing, is the error message consistent with the help documentation?

## References

- [Spring Shell – Built-in Help](https://docs.spring.io/spring-shell/reference/commands/builtin/help.html)
- [Spring Shell – Command Syntax](https://docs.spring.io/spring-shell/reference/commands/syntax.html)
- [Spring Shell – Organizing Commands](https://docs.spring.io/spring-shell/reference/commands/organize.html)
- [Spring Shell API – @Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/annotation/Command.html)
- [Spring Shell API – Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html)
