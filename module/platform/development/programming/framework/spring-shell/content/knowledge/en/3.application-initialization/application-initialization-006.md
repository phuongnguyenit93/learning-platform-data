# Checking Commands in Help Before Testing Business Logic

When starting a Spring Shell application, seeing the terminal prompt is not enough to conclude the application is ready. Spring may create the application context successfully while a command class was not scanned, a method was not registered, or a command name does not display as designed. Users will then be unable to discover or invoke the intended operations properly.

Therefore, after starting the application, check the `help` command first. The help listing shows which commands Spring Shell recognized along with their short descriptions. Detailed help for each command shows its syntax, arguments, options, data types, and required flags. This acts as a CLI interface smoke test: confirming that the command layer initialized and published properly before testing data or business rules.

Spring Shell supports building command-line applications through command declarations, argument handling, validation, help, and auto-completion. This lesson focuses on one step of the initialization process: reading and inspecting help to confirm the interface contract the application publishes to users.

After this lesson, you will be able to:

- Use `help` to verify the command catalog after the application starts.
- Use detailed help to inspect a command's syntax and metadata.
- Detect unregistered commands, incorrect names or descriptions, missing option metadata, and unavailable commands.
- Separate command registration checks from validation and business logic checks.
- Incorporate help checks into manual startup testing and integration tests.

> The primary examples use the `org.springframework.shell.standard` annotation API with `@ShellComponent`, `@ShellMethod`, and `@ShellOption`, compatible with Spring Shell applications using that annotation model. Spring Shell also has the `@Command` and `@Option` model; metadata attribute names may differ. Always cross-reference APIs with your project's dependency version.

## 1. Why Check Help First?

A CLI application has at least three layers that must work properly:

1. **Application initialization:** Spring creates the application context, configures Spring Shell, and initializes dependent beans.
2. **Command registration:** Spring Shell discovers commands, reads their names, groups, descriptions, and parameters, and registers them in the command catalog.
3. **Execution:** when a user invokes a command, the application converts inputs, runs validation, executes business logic, and returns results.

If the command registration step fails, testing business logic is meaningless. For example, `createCustomer()` may be written properly and its service may work, yet if the command class is not discovered by component scanning, users cannot invoke `customer create`.

```mermaid
flowchart TD
    A[Start Spring application] --> B[Create application context]
    B --> C[Discover and register commands]
    C --> D[Run help to check command catalog]
    D --> E{Are names, groups, and descriptions correct?}
    E -- No --> F[Fix command configuration or metadata]
    F --> C
    E -- Yes --> G[Check detailed help for each command]
    G --> H{Are arguments and options correct?}
    H -- No --> F
    H -- Yes --> I[Check validation and business logic]
```

Help serves as an interface specification that both users and scripts can rely on. If the command catalog is wrong, fix registration or declaration issues before running test cases that create, update, or delete data.

## 2. Checking the Command Catalog with `help`

Run the application as usual for your project. When the shell displays the prompt, enter:

```text
help
```

The built-in `help` command lists the commands recognized by the shell alongside their short descriptions. The listing is typically organized by groups, such as built-in commands and business commands:

```text
my-shell:> help

AVAILABLE COMMANDS

Built-In Commands
    help: Display help about available commands
    clear: Clear the terminal screen
    quit, exit: Exit the shell
    version: Show version info

Customers
    customer create: Create a new customer.
    customer find: Find a customer by ID.
    customer list: List customers.
```

This is an illustrative example; group names, ordering, alignment, and built-in commands depend on the version, configuration, and help template of your application.

When reading the list, verify the following points:

- **All business commands appear.** Every operation the application is expected to expose has an entry in the catalog.
- **Command names are accurate.** Do names match the designed prefixes, spaces, hyphens, and spelling?
- **Groups are meaningful.** Are related commands placed in appropriate groups so users can find them easily?
- **Short descriptions are helpful.** Does every command have a description stating what it does? Avoid empty descriptions or ones that merely repeat the command name.
- **Built-in commands still work.** Commands like `help`, `clear`, `version`, `history`, `script`, or `exit` may appear depending on the configuration and dependencies in use.
- **Unavailable commands are understood properly.** A command may be registered yet temporarily unavailable due to application state. Spring Shell 3.x still includes these commands in the help listing; some versions or templates may mark that status separately.

Do not conclude the application is missing commands just because ordering or formatting differs from an example. Compare names, groups, and descriptions against your project's design.

### Command Missing from the List

If a command does not appear in `help`, check in order:

1. Is the command class scanned by Spring? In the classic annotation model, the class is typically annotated with `@ShellComponent` and falls within the component scan scope.
2. Does the method have a command registration annotation such as `@ShellMethod`?
3. Is the declared name correct? Check `key` or the command name and its aliases.
4. Did the application load the module or configuration containing the command?
5. Is the command configured as hidden or disabled in the command catalog?
6. Was the built-in `help` command disabled or replaced?

A command marked as unavailable can still appear in `help`. Therefore, distinguish between **not registered** and **registered but currently unexecutable**. The two cases have different causes and fixes.

## 3. Checking Details of a Single Command

After confirming the catalog, request detailed help for each important command:

```text
help customer find
```

For multi-word commands, you can pass the full name via the `--command` option:

```text
help --command "customer find"
```

Detailed help typically includes these sections:

- `NAME`: command name and description.
- `SYNOPSIS`: overall command invocation syntax.
- `OPTIONS`: option names, aliases, data types, descriptions, and mandatory/optional status.

Illustrative example:

```text
NAME
    customer find - Find a customer by ID.

SYNOPSIS
    customer find --id String

OPTIONS
    -i or --id String
        Customer ID to look up.
        [Mandatory]
```

Cross-check the help output against the command method signature. If the method requires `id` yet help shows the option as optional, or if `--id`'s description misstates its purpose, users may invoke the command incorrectly even though the code compiles.

### Example Command Declaration with Clear Metadata

```java
import org.springframework.shell.standard.ShellCommandGroup;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
@ShellCommandGroup("Customers")
public class CustomerCommands {

    @ShellMethod(
            key = "customer find",
            value = "Find a customer by ID.")
    public String find(
            @ShellOption(
                    value = {"-i", "--id"},
                    help = "Customer ID to look up.") String id) {
        return "Looking up customer " + id;
    }

    @ShellMethod(
            key = "customer list",
            value = "List customers with a result limit.")
    public String list(
            @ShellOption(
                    value = {"-l", "--limit"},
                    defaultValue = "20",
                    help = "Maximum number of customers to display.") int limit) {
        return "List limit: " + limit;
    }
}
```

In the example:

- `@ShellComponent` lets Spring discover the command class.
- `@ShellCommandGroup` places the commands under the `Customers` group in help.
- `@ShellMethod.key` publishes the command name; `value` provides the short description.
- `@ShellOption.value` sets the long name and short alias for the parameter.
- `@ShellOption.help` describes the parameter's meaning in detailed help.
- `defaultValue` indicates the user may omit `--limit` and receive the default value `20`.

When running `help`, you should see `customer find` and `customer list` under the `Customers` group. When running `help customer find`, you should see `--id` as a mandatory input with alias `-i`. With `help customer list`, you should see the limit option along with its default value. Exact rendered output may vary by version and template.

### Aliases and Multi-Word Command Names

If a method has multiple invocation names, verify that aliases are published or queryable via help in the manner supported by your version:

```java
@ShellMethod(
        key = {"customer find", "customer get"},
        value = "Find a customer by ID.")
public String find(
        @ShellOption(value = {"-i", "--id"}) String id) {
    return "Looking up customer " + id;
}
```

Both `customer find` and `customer get` invoke the same method. Keep one memorable primary name and only add aliases when there is a clear compatibility or shorthand need. For multi-word command names, use quotes when passing the full name to `--command` so the parser treats it as a single value.

## 4. Checking `--help` and `-h`

In addition to the `help` command, Spring Shell 3.x can automatically add `--help` and `-h` help options to registered commands. When enabled, these options display help instead of executing the command handler.

Try with the sample command:

```text
customer find --help
customer find -h
```

The output should be the usage guide for `customer find`. No customer lookup operation should run merely because the user requested help. If the project disables or customizes help options, use the built-in `help` command as the standard check and verify the corresponding configuration.

Do not confuse `--help` with a business option declared by the method itself. Help options are handled by the framework before invoking command logic. Across different APIs and configurations, automatic help option injection may vary; check the documentation for your exact Spring Shell version.

## 5. Checking Availability Status in the Help Listing

Some commands can only run after the application reaches a specific state. For example, `report export` is only available after configuring a data source. Spring Shell lets you associate a command with an availability provider.

```java
import org.springframework.shell.Availability;
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellMethodAvailability;

@ShellComponent
public class ReportCommands {

    private boolean dataSourceReady;

    @ShellMethod(key = "report connect", value = "Connect to the report data source.")
    public String connect() {
        // Replace with actual connection logic.
        dataSourceReady = true;
        return "Data source is ready.";
    }

    @ShellMethod(key = "report export", value = "Export the report.")
    @ShellMethodAvailability("exportAvailability")
    public String export() {
        return "Exporting report.";
    }

    public Availability exportAvailability() {
        return dataSourceReady
                ? Availability.available()
                : Availability.unavailable("data source is not connected");
    }
}
```

Right after startup, `report export` is registered yet unavailable. The Spring Shell 3.x help catalog still lists this command; depending on the version or template, its unavailable state may be indicated. After running `report connect`, the command becomes available.

Check both scenarios separately:

1. **Before connecting:** does the command appear in help, and is the reason it is unavailable clear?
2. **After connecting:** is availability updated and can the command run?

Do not treat a command's appearance in `help` as proof that business preconditions are satisfied. Help describes the command catalog; availability reflects whether it can currently be invoked; business logic still needs execution test cases.

## 6. Post-Startup Smoke Test Workflow

Run checks in the following order in a development environment or CI environment capable of launching the application:

| Step | Action | What to Confirm |
|---|---|---|
| 1 | Start the application | Application context and Spring Shell initialize cleanly; prompt appears in interactive mode. |
| 2 | Run `help` | Built-in and business command catalogs are displayed. |
| 3 | Review names and groups | No missing commands, wrong names, wrong groups, or unexpectedly blank descriptions. |
| 4 | Run `help --command "customer find"` | Command name, syntax, and description are accurate. |
| 5 | Check `--help` or `-h` | Help is displayed and business processing is not invoked. |
| 6 | Check conditional commands | Availability status and unavailability reason match the initial state. |
| 7 | Run valid and invalid input cases | Verify type conversion, validation, errors, and business output. |

Example short verification session:

```text
my-shell:> help
my-shell:> help --command "customer find"
my-shell:> help --command "customer list"
my-shell:> customer find --help
my-shell:> customer list --help
```

In the final step, proceed to invoke real commands with appropriate test data only after help matches the design. If commands create or delete data, use an environment and test dataset dedicated to those operations.

## 7. Adding Help Checks to Automated Tests

Manual checking is helpful when developing new commands, but it should not be the only way to catch command registration errors. You can build an integration smoke test that loads the same Spring application configuration and runs the help command using the test client or shell testing utilities supported by your Spring Shell version.

A test suite can be organized into groups:

| Test Group | What to Verify | Defects Caught |
|---|---|---|
| Command catalog | Expected command names appear in `help` | Unscanned class, missing annotation, wrong name, or hidden command. |
| Command description | Each command has a purposeful short description | Missing or outdated metadata. |
| Detailed help | Parameters, aliases, types, defaults, and descriptions match design | Wrong option name, wrong default value, or wrong required flag. |
| Availability | State-dependent commands are marked accurately in initial states | Inverted availability condition or stale state. |
| Help options | `--help` and `-h` show help without running business logic | Help option disabled or misinterpreted as business input. |

When asserting against `help` output, prioritize verifying the presence of command names and essential metadata. Avoid brittle assertions on whitespace, padding, or line ordering unless the application guarantees those formatting details. If the team intentionally treats the entire help output as a stable contract, snapshot tests can be used, provided snapshots are deliberately updated when templates change.

A good test should prove two independent things:

- Spring Shell has exposed the expected command interface.
- When invoking a command with concrete inputs, the application processes it properly and returns the expected result.

Do not infer the second from the outcome of the first. `help` does not verify database connectivity, valid permissions, correct validation, or committed transactions.

## 8. Troubleshooting Incorrect Help Output

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Cannot run `help` | Built-in command was not loaded, disabled, or replaced | Check Spring Shell dependencies and built-in command configuration. |
| `help` does not list business commands | Command class outside component scan scope or missing annotation | Check package scanning, `@ShellComponent`, and `@ShellMethod`. |
| Command appears with unexpected name | Declared `key` or name is incorrect | Standardize command names and aliases according to the designed interface. |
| Command description is empty or unclear | Missing `value` or `description` | Write a concise description using a verb and clear target object. |
| Option lacks description | No help/description declared for parameter | Add metadata for each important option. |
| Option shows as optional despite being required | Missing required configuration or unintended default | Check `defaultValue`, required settings, and method signature. |
| `--help` executes the command method | Help options are disabled or version behavior differs | Use built-in `help` and inspect help options configuration. |
| Command stays unavailable | Availability provider reads wrong state or never updates | Check bean lifecycle and availability condition. |
| Help does not group commands as expected | Group configuration or template grouping mode | Check `@ShellCommandGroup` and help template configuration. |

When investigating, change one registration or metadata factor at a time and re-run `help`. This isolates whether the problem stems from component scanning, command declarations, configuration, or templates.

## 9. Completion Criteria for Help Verification

The help smoke test step can be considered complete when:

- The application starts up and the shell accepts commands.
- `help` runs and lists all expected commands.
- Command names, aliases, groups, and short descriptions are accurate.
- Detailed help accurately reflects parameters, data types, required flags, default values, and option descriptions.
- Conditional commands show appropriate availability states.
- Help options render properly without triggering business logic.
- The smoke test is repeatable in the test environment.

After this step, proceed to verify validation, auto-completion, interactive and script execution modes, output formatting, exit codes, business testing, and distribution packaging. Those parts verify CLI execution behavior; help is the first gate ensuring users can find and understand commands properly.

## References

- [Spring Shell 3.3 – Built-in Help Command](https://docs.spring.io/spring-shell/reference/3.3/commands/builtin/help.html): command listing, detailed help, and template configuration.
- [Spring Shell 3.3 – Help Options](https://docs.spring.io/spring-shell/reference/3.3/commands/helpoptions.html): `--help` and `-h` options.
- [Spring Shell 3.3 – Getting Started](https://docs.spring.io/spring-shell/reference/3.3/getting-started.html): registering commands with `@ShellComponent`, `@ShellMethod`, and how commands appear in help.
- [Spring Shell `@ShellOption` API](https://docs.spring.io/spring-shell/docs/current/api/org/springframework/shell/standard/ShellOption.html): option names, arity, default values, and parameter descriptions.
