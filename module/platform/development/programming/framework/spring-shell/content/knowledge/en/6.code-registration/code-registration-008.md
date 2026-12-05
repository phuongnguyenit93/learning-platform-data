# CommandRegistry and Dynamic Command Registration in 4.x

Spring Shell 4 allows building commands in Java code and registering them into the shell through **CommandRegistry**. This approach fits when the command set changes based on enabled modules, licensed features, active connections, or deployment configuration. The application can add commands when a feature becomes ready and remove them when the feature is no longer offered.

In Spring Shell 4.0.4, **CommandRegistry** is a class holding the set of commands known to the shell. The registry is populated automatically from beans of type **Command** in the Spring ApplicationContext and also supports registering or unregistering commands while the application is running. A command name is a unique identifier in the registry.

This article focuses on the programmatic registration model of Spring Shell 4.x. Examples use the **org.springframework.shell.core.command** package. Do not reuse **CommandRegistration** or **CommandCatalog** from the 3.x line in 4.x code.

| Spring Shell 3.x | Spring Shell 4.x |
|---|---|
| **CommandRegistration** describes a command | **Command** is the execution contract |
| **CommandCatalog** stores registrations | **CommandRegistry** stores commands |
| **CommandCatalog.register()** and **unregister()** | **CommandRegistry.registerCommand()** and **unregisterCommand()** |
| Registration and target resolver API | **Command.Builder** or **AbstractCommand** |

## 1. When Do You Need Programmatic Command Registration?

Spring Shell has two ways to define commands:

| Definition Style | How It Works | When to Use |
|---|---|---|
| Annotation model | Place **@Command** on a method of a Spring bean | Stable command set known before application startup |
| Programmatic model | Create a **Command** object with a builder or **AbstractCommand** class | Commands created from configuration, modules, or runtime state |

For example, a system administration CLI has core commands such as **help**, **version**, and **status**. When the user enables the reporting module, the application registers **report-preview**. When the module is disabled, that command is removed from the shell. If the command list is fixed, annotations or **Command** beans suffice. If the list needs to change at runtime, managing the registry directly is a better fit.

One distinction to keep in mind:

- **Command registration** determines whether the shell knows about and recognizes the command.
- **Availability** determines whether a registered command can execute in the current state.

If a command should appear in help but only run after the user connects, keep the command in the registry and use **AvailabilityProvider**. If a command should only exist while a module is active, register and unregister it along with the module lifecycle.

With the annotation model, **@Command** methods must live in a managed Spring bean. Spring Boot 4 enables command scanning automatically; if running Spring Framework without Boot, enable discovery with **@EnableCommand**. With the programmatic model, beans of type **Command** are collected automatically by the registry from the ApplicationContext.

## 2. Command and CommandRegistry in the 4.x Architecture

**Command** is the contract of a command. It provides the name, description, help, group, aliases, options, arguments, providers, and execution method. **Command.Builder** builds a command object without requiring you to implement the full contract manually.

**CommandRegistry** holds registered commands and provides lookup, addition, and removal operations:

| Method | Purpose |
|---|---|
| **getCommands()** | Retrieves the current set of commands |
| **getCommandByName(name)** | Finds a command by name |
| **getCommandByAlias(name)** | Finds a command via alias |
| **getCommandsByPrefix(prefix)** | Retrieves commands matching a prefix |
| **registerCommand(command)** | Registers a command |
| **unregisterCommand(command)** | Unregisters a command |
| **clearCommands()** | Removes all commands from the registry |

Command names are unique. Therefore, applications should choose stable names and avoid collisions between application commands, extension modules, and built-in commands. Before registering a dynamic command, you can use **getCommandByName()** to check whether the name is already in use.

~~~mermaid
flowchart TD
    A["Spring ApplicationContext"] --> B["Command bean"]
    B --> C["CommandRegistry"]
    D["Module or feature enabled"] --> E["Command.Builder"]
    E --> F["Command object"]
    F --> G["registerCommand(command)"]
    G --> C
    C --> H["CommandParser and CommandExecutor"]
    H --> I["Shell executes command"]
    J["Module or feature disabled"] --> K["unregisterCommand(command)"]
    K --> C
~~~

The registry is the shared data source the shell uses to look up commands. Components such as the parser, executor, help, and completion use this command list to serve users.

## 3. Creating Commands with Command.Builder

For simple commands, **Command.builder()** is the most concise approach. You can declare the name, description, group, help, aliases, options, arguments, availability provider, completion provider, exception mapper, and execution logic.

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
class CliCommandConfiguration {

    @Bean
    Command pingCommand() {
        return Command.builder()
                .name("ping")
                .description("Check if the CLI is active.")
                .group("System")
                .aliases("health-check")
                .execute(context -> {
                    context.outputWriter().println("pong");
                });
    }
}
~~~

Beans of type **Command** are automatically added to **CommandRegistry** by Spring Shell. Therefore, when defining a command as a bean, do not call **registerCommand()** again. Registering the same command both ways can cause name collisions or duplicate registrations.

The builder's **execute()** method supports two callback forms:

- **Consumer<CommandContext>** when the command writes output itself via **context.outputWriter()**.
- **Function<CommandContext, String>** when the command returns a string to display.

Example returning a string:

~~~java
@Bean
Command greetingCommand() {
    return Command.builder()
            .name("greeting")
            .description("Display a greeting.")
            .execute(context -> "Hello from Spring Shell");
}
~~~

If you need lower-level control over exit codes or help handling, you can extend **AbstractCommand**. This class provides utilities for the **-h** and **--help** help options, writes output, and requires implementing **doExecute(CommandContext)** to return an **ExitStatus**.

~~~java
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

Command command = new AbstractCommand("sync", "Synchronize data") {

    @Override
    public ExitStatus doExecute(CommandContext context) {
        println("Synchronization complete", context);
        return ExitStatus.OK;
    }
};
~~~

The builder fits most ordinary commands. Use **AbstractCommand** when you need deeper customization of execution and exit codes.

## 4. Declaring Options and Arguments in the Programmatic Model

In the annotation model, Java parameters and the **@Option** and **@Argument** annotations describe inputs. In the programmatic model, the application builds metadata with **CommandOption** and **CommandArgument** and passes them into the builder.

### 4.1. CommandOption

**CommandOption.with()** creates a builder for an option. You can declare short name, long name, description, data type, required flag, and default value.

~~~java
import org.springframework.shell.core.command.CommandOption;

CommandOption formatOption = CommandOption.with()
        .shortName('f')
        .longName("format")
        .description("Report format")
        .type(String.class)
        .required(false)
        .defaultValue("json")
        .build();
~~~

Then attach the option to the command:

~~~java
Command command = Command.builder()
        .name("report-preview")
        .description("Preview report.")
        .options(formatOption)
        .execute(context -> {
            CommandOption option = context.getOptionByLongName("format");
            String format = option == null || option.value() == null
                    ? "json"
                    : option.value();

            context.outputWriter().println("Format: " + format);
        });
~~~

Users can invoke:

~~~text
report-preview
report-preview --format=csv
report-preview -f csv
~~~

**CommandContext.getOptionByLongName()** retrieves the option parsed in the current invocation. The runtime value is read from **CommandOption.value()**. The default value declared in metadata lets the shell handle cases where the user omits the option.

### 4.2. CommandArgument

Arguments are positional inputs to a command. **CommandArgument.Builder** allows declaring the index, description, data type, default value, and whether the argument accepts multiple values.

~~~java
import org.springframework.shell.core.command.CommandArgument;

CommandArgument fileArgument = new CommandArgument.Builder()
        .index(0)
        .description("Input file path")
        .type(String.class)
        .build();
~~~

Attach the argument to the command and read its value from the context:

~~~java
Command command = Command.builder()
        .name("inspect-file")
        .description("Read file information.")
        .arguments(fileArgument)
        .execute(context -> {
            CommandArgument argument = context.getArgumentByIndex(0);
            String file = argument == null ? "" : argument.value();
            context.outputWriter().println("File to inspect: " + file);
        });
~~~

The corresponding command looks like **inspect-file README.md**. Use options when callers need to pass explicitly named values; use arguments when the value's position is a natural part of the command syntax.

## 5. Dynamic Command Registration at Runtime

When commands depend on module or feature state, you can inject **CommandRegistry** into a Spring bean that manages command lifecycles. This bean creates the command, registers it when the feature is enabled, and unregisters it when the feature is disabled.

The following example registers a report preview command when the reporting module is activated:

~~~java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.stereotype.Component;

@Component
public class ReportCommandManager {

    private static final String COMMAND_NAME = "report-preview";

    private final CommandRegistry commandRegistry;
    private final ReportService reportService;

    private Command registeredCommand;

    public ReportCommandManager(
            CommandRegistry commandRegistry,
            ReportService reportService) {
        this.commandRegistry = commandRegistry;
        this.reportService = reportService;
    }

    public synchronized void enableReportModule() {
        if (registeredCommand != null) {
            return;
        }

        if (commandRegistry.getCommandByName(COMMAND_NAME) != null
                || commandRegistry.getCommandByName("preview-report") != null
                || commandRegistry.getCommandByAlias("preview-report") != null) {
            throw new IllegalStateException(
                    "Command name or alias is already in use"
            );
        }

        CommandOption formatOption = CommandOption.with()
                .shortName('f')
                .longName("format")
                .description("Report format")
                .type(String.class)
                .required(false)
                .defaultValue("json")
                .build();

        Command command = Command.builder()
                .name(COMMAND_NAME)
                .description("Preview report.")
                .group("Reports")
                .aliases("preview-report")
                .options(formatOption)
                .execute(context -> {
                    CommandOption option =
                            context.getOptionByLongName("format");
                    String format = option == null || option.value() == null
                            ? "json"
                            : option.value();

                    String report = reportService.preview(format);
                    context.outputWriter().println(report);
                });

        commandRegistry.registerCommand(command);
        registeredCommand = command;
    }

    public synchronized void disableReportModule() {
        if (registeredCommand == null) {
            return;
        }

        commandRegistry.unregisterCommand(registeredCommand);
        registeredCommand = null;
    }
}
~~~

In this example:

1. **ReportCommandManager** receives the registry and business service via constructor injection.
2. **enableReportModule()** checks whether the command is already registered by the manager and whether the name already exists in the registry.
3. The manager builds **CommandOption**, then uses **Command.builder()** to build the command.
4. **registerCommand(command)** adds the command to the registry.
5. The manager retains the exact command object that was registered.
6. **disableReportModule()** passes that object to **unregisterCommand()**, then clears the managed reference.

Keeping a reference to the registered command is essential because the **unregisterCommand()** API takes a **Command** object, not a command name. This also lets the manager know precisely which command belongs to the module lifecycle it manages.

Methods are marked **synchronized** to serialize enable/disable calls through the same manager. If the application has multiple components registering commands, centralize operations through a shared management mechanism to avoid two places checking the same name and registering simultaneously.

In a real application, you can call **enableReportModule()** after a module loads, a user activates a feature, or configuration enables reporting. When the module stops or is disabled, call **disableReportModule()** to remove the command from the shell.

## 6. Customizing the Registry at Application Startup

Not every extra command needs dynamic registration after startup. If you want to add commands from configuration when the shell initializes, use **CommandRegistryCustomizer**.

This is a functional interface with the method **customize(CommandRegistry)**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.autoconfigure.CommandRegistryCustomizer;
import org.springframework.shell.core.command.Command;

@Configuration
class RegistryConfiguration {

    @Bean
    CommandRegistryCustomizer addDiagnosticsCommand() {
        return registry -> {
            if (registry.getCommandByName("diagnostics") == null) {
                Command command = Command.builder()
                        .name("diagnostics")
                        .description("Display diagnostic information.")
                        .group("System")
                        .execute(context -> {
                            context.outputWriter()
                                    .println("CLI is active");
                        });

                registry.registerCommand(command);
            }
        };
    }
}
~~~

You can distinguish two cases:

| Need | Implementation |
|---|---|
| Fixed command created from Spring configuration | Declare a bean of type **Command** |
| Add commands when the registry is customized at startup | **CommandRegistryCustomizer** |
| Enable/disable commands after application startup | Inject **CommandRegistry**, call **registerCommand()**/**unregisterCommand()** |

The default registry automatically loads commands defined in the ApplicationContext. Therefore, do not create a **Command** bean and also register that same command via a customizer without a specific reason. Pick one lifecycle owner per command to avoid name collisions and confusion.

## 7. Distinguishing Dynamic Registration and AvailabilityProvider

Not every feature state change requires adding or removing commands. Decide based on the experience the CLI should offer:

| Scenario | Approach |
|---|---|
| Reporting module is not installed or user is not licensed | Do not register or unregister the module's commands |
| Data download command always exists, but only works after connecting | Keep the command and attach **AvailabilityProvider** |
| Command needs to suggest selectable formats | Attach **CompletionProvider** |
| A command is enabled by configuration right at startup | Use a **Command** bean or **CommandRegistryCustomizer** |
| A plugin is loaded or unloaded while the application runs | Register or unregister directly via the registry |

Example where the command remains in help but only runs when connected:

~~~java
import org.springframework.shell.core.command.availability.Availability;

Command downloadCommand = Command.builder()
        .name("download")
        .description("Download data from server.")
        .availabilityProvider(() -> connectionService.isConnected()
                ? Availability.available()
                : Availability.unavailable("you are not connected"))
        .execute(context -> {
            downloadService.downloadLatest();
            context.outputWriter().println("Data downloaded");
        });
~~~

Availability describes the command's current state. The registry describes the set of commands managed by the shell. Using the right mechanism ensures help and interactive behavior accurately reflect application capabilities.

## 8. Managing Aliases, Command Groups, and Hidden Commands

**Command.Builder** supports metadata that helps organize commands:

- **name()** sets the command name.
- **description()** sets the short description appearing in help listings.
- **help()** provides detailed instructions.
- **group()** places the command into a group.
- **aliases()** declares alternative names.
- **hidden(true)** hides the command from standard command listings.
- **options()** and **arguments()** declare parameters.
- **availabilityProvider()**, **completionProvider()**, and **exitStatusExceptionMapper()** attach extension behaviors.

Example:

~~~java
Command maintenanceCommand = Command.builder()
        .name("maintenance-check")
        .description("Check maintenance mode.")
        .help("Use this command to view the system maintenance status.")
        .group("Administration")
        .aliases("maintenance-status", "maint-check")
        .hidden(false)
        .execute(context -> {
            context.outputWriter().println("System is running");
        });
~~~

Aliases preserve compatibility with older invocations or provide convenient short names. Groups keep help organized by topic. Hidden suits internal or support commands, though hiding a command is not an authorization mechanism. If a command can alter sensitive data, the service must still verify caller permissions.

Do not register two commands with the same name; also check aliases to prevent users from accidentally invoking the wrong command. When unregistering, check both command name and aliases in the registry to confirm all invocation paths for the command have been removed from the active set.

## 9. CommandRegistry and Plugin Lifecycle

A CLI application can split commands by module:

~~~mermaid
flowchart TD
    A["Application starts"] --> B["Core commands"]
    B --> C["CommandRegistry"]
    D["Plugin loaded"] --> E["PluginCommandManager"]
    E --> F["Build Command"]
    F --> G["registerCommand"]
    G --> C
    H["User runs plugin command"] --> I["Command executes"]
    I --> J["Plugin service"]
    K["Plugin unloaded"] --> L["unregisterCommand"]
    L --> C
~~~

Typical lifecycle:

1. Core commands are created from Spring beans at application startup.
2. Modules/plugins are loaded and initialize required services.
3. The manager creates commands based on capabilities provided by the plugin.
4. The manager registers commands into the registry.
5. Users invoke commands; commands forward requests to the plugin's services.
6. When the plugin stops, the manager unregisters commands before releasing resources used by those commands.

Teardown order matters. If plugin services or resources are closed while commands remain registered, users could invoke a command and hit errors due to inactive dependencies. Always unregister commands before closing services or connections they rely on.

CommandRegistry manages command discovery and lookup. It does not manage plugin lifecycles itself, load JARs, create classloaders, or close module resources. Those responsibilities belong to the application's plugin or module manager.

## 10. Common Pitfalls in Programmatic Registration

| Issue | Cause | Resolution |
|---|---|---|
| Command does not appear in help | Command not registered or bean not placed in ApplicationContext | Check **Command** bean or **registerCommand()** call |
| Duplicate command name | Multiple modules use the same name | Plan namespaces and check **getCommandByName()** before registering |
| Cannot unregister command | Calling **unregisterCommand()** with a different object than the one registered | Store the command object in the manager |
| Command persists after plugin stops | Forgot to call **unregisterCommand()** | Tie registration/unregistration to plugin lifecycle |
| Bean command registered twice | Both declared a **Command** bean and called **registerCommand()** for it | Pick a single lifecycle management approach |
| Alias triggers wrong command | Duplicate or unmanaged alias | Check aliases on registration and follow naming conventions |
| Command calls closed service | Unloaded plugin resources before removing command | Unregister command before closing dependencies |
| Help does not reflect current features | Incorrect hidden state or stale registry | Verify registration lifecycle and hidden metadata |

Do not call **clearCommands()** just to remove one plugin. That method clears every command in the registry, potentially including help, version, script, and commands from other modules. Use **unregisterCommand(command)** for each command owned by the module.

## 11. Testing Registration and Unregistration

Testing dynamic commands should focus on lifecycle and observable outcomes:

1. When the manager enables a module, **getCommandByName()** finds the new command.
2. Users can invoke the command via the shell test client or corresponding parser/executor and receive the expected output.
3. Aliases resolve to the right command.
4. Options and arguments parse with the right types and default values when omitted.
5. When the manager disables the module, **getCommandByName()** no longer returns that command.
6. Invoking the removed command no longer executes the old command.
7. Enabling the module multiple times does not create duplicate commands.
8. Disabling the module multiple times does not raise errors from repeated unregistration.
9. Core commands and other plugins' commands still work after one plugin is removed.

Simple registry test example:

~~~java
@Test
void shouldRegisterAndUnregisterReportCommand() {
    manager.enableReportModule();

    assertThat(commandRegistry.getCommandByName("report-preview"))
            .isNotNull();

    manager.disableReportModule();

    assertThat(commandRegistry.getCommandByName("report-preview"))
            .isNull();
}
~~~

This tests the registry lifecycle. In addition, test **ReportService** business logic independently to confirm the command acts strictly as an adapter. When you need to verify output and full command-line parsing, use Spring Shell's **ShellTestClient** to run commands through the real execution pipeline.

If the application permits multiple threads to toggle modules, test concurrent requests as well. The manager should serialize registry updates and prevent two modules from registering the same command name.

## 12. Choosing the Right Registration Approach

Use these guidelines when designing a CLI:

- Fixed, simple command set: declare with **@Command**.
- Programmatically defined commands always present from startup: declare a bean of type **Command**.
- Additional commands added during initialization: use **CommandRegistryCustomizer**.
- Commands dependent on modules or runtime state: inject **CommandRegistry** and manage **registerCommand()**/**unregisterCommand()**.
- Commands that stay visible but only run when conditions are met: use **AvailabilityProvider**.
- Commands needing dynamically defined options/arguments: build **CommandOption** and **CommandArgument** and pass them to **Command.Builder**.

Every command should have a clear lifecycle owner. Knowing which module creates, registers, and unregisters each command prevents orphaned commands, name collisions, and calls to closed dependencies.

## References

- [Spring Shell 4.0.4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) — annotation model, programmatic model, and dynamic registration/unregistration.
- [Spring Shell 4.0.4 API — CommandRegistry](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandRegistry.html) — lookup, registration, and unregistration methods.
- [Spring Shell 4.0.4 API — Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html) — execution contract and command metadata.
- [Spring Shell 4.0.4 API — Command.Builder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.Builder.html) — builder properties, options, arguments, and execution callbacks.
- [Spring Shell 4.0.4 API — CommandOption.Builder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.Builder.html) — declaring options in code.
- [Spring Shell 4.0.4 API — CommandArgument.Builder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandArgument.Builder.html) — declaring arguments in code.
- [Spring Shell 4.0.4 API — CommandRegistryCustomizer](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/autoconfigure/CommandRegistryCustomizer.html) — customizing the registry.
- [Spring Shell 4.0.4 API — AbstractCommand](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/AbstractCommand.html) — base class for custom commands.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — changes from CommandRegistration/CommandCatalog to Command/CommandRegistry.
