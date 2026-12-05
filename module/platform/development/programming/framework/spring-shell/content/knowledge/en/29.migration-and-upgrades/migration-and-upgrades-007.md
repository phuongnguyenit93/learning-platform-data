# Migrating CommandRegistration and CommandCatalog to Command and CommandRegistry

In Spring Shell 3.x, the programmatic command registration model revolves around two objects: **CommandRegistration** describes the command name, options, target, and related attributes; **CommandCatalog** stores registrations so the shell can find and execute them. This model separates command definition from execution, but multiple intermediate layers such as target specs, resolvers, customizers, and exception resolvers make tracing a command rather complex.

Spring Shell 4 replaces that model with **Command** and **CommandRegistry**. A Command holds both metadata and execution behavior; the registry holds the Commands known to the shell and allows registering or unregistering commands at runtime.

Upgrading is therefore not just renaming two classes. You must move definitions, options, arguments, and target logic into Command; move add/remove command operations to CommandRegistry; and redesign any legacy CommandResolver or CommandCatalogCustomizer implementations if the application uses them.

## 1. The Two Models and Responsibilities of Each Object

In Spring Shell 3.x, a command is typically constructed as a **CommandRegistration** and placed into **CommandCatalog**. Registration stores the command descriptor and how to invoke the target. Catalog manages registrations, supports registering/unregistering, and can combine resolvers to discover commands dynamically and customizers to modify the catalog during initialization.

In Spring Shell 4, **Command** is the command execution contract. It provides metadata such as name, description, group, help, aliases, options, arguments, completion, and availability; and it defines the **execute(CommandContext)** method returning an **ExitStatus**. **CommandRegistry** holds registered Commands.

| Spring Shell 3.x | Spring Shell 4 | Role after migration |
|---|---|---|
| **CommandRegistration** | **Command** | Defines command, metadata, and execution behavior |
| **CommandRegistration.Builder** | **Command.Builder** | Builds a command via builder |
| **CommandRegistration.TargetSpec** | **Command.Builder.execute(...)** or **AbstractCommand** | Declares command execution behavior |
| **CommandRegistration.OptionSpec** | **CommandOption** | Declares options |
| Target method/consumer/function | Lambda or class implementing Command | Processes input and business logic |
| **CommandCatalog** | **CommandRegistry** | Stores and manages known commands |
| **CommandCatalog.register(...)** | **CommandRegistry.registerCommand(...)** | Registers a command |
| **CommandCatalog.unregister(...)** | **CommandRegistry.unregisterCommand(...)** | Unregisters a command |
| **CommandCatalog.getRegistrations()** | **CommandRegistry.getCommands()** | Reads the list of commands |
| **CommandResolver** | No 1:1 replacement | Register/unregister commands via events or use availability providers |
| **CommandCatalogCustomizer** | Command beans or startup logic using registry | Registers commands at startup or customizes after context is ready |

Important distinction: **CommandRegistry is a class in Spring Shell 4**, not an interface directly mirroring CommandCatalog. It manages complete Command objects rather than registration descriptors.

## 2. Prepare Before Upgrading

Spring Shell 4 is based on Spring Framework 7 and requires Spring Boot 4 when integrated with Boot. Before changing command APIs, upgrade the application to the latest Spring Shell 3.4.x release to address smaller changes within the 3.x branch first.

Check old dependencies and imports:

~~~java
import org.springframework.shell.command.CommandRegistration;
import org.springframework.shell.command.CommandCatalog;
~~~

In Spring Shell 4, the new command APIs live under the package:

~~~java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.CommandOption;
import org.springframework.shell.core.command.CommandArgument;
import org.springframework.shell.core.command.ExitStatus;
~~~

Do not keep both Spring Shell 3 and 4 dependencies in the same runtime to delay migration. The two generations have different command models and packages; upgrade dependencies together, then fix code based on compiler errors and tests.

## 3. From CommandRegistration to Command

Spring Shell 3.x example registering a command with a target function:

~~~java
CommandRegistration registration = CommandRegistration.builder()
        .command("report show")
        .description("Show report.")
        .group("reports")
        .withTarget()
            .function(context -> reportService.render("table"))
            .and()
        .build();

commandCatalog.register(registration);
~~~

Registration describes the name, description, group, and target. The function receives **CommandContext** and returns the content to display in the shell.

In Spring Shell 4, behavior is placed directly into Command:

~~~java
import org.springframework.shell.core.command.Command;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class BasicReportCommandConfiguration {

    @Bean
    Command reportShowCommand(ReportService reportService) {
        return Command.builder()
                .name("report show")
                .description("Show report.")
                .group("reports")
                .execute(context -> reportService.render("table"));
    }
}
~~~

This example uses **Command.Builder.execute(Function<CommandContext, String>)**. The returned string is printed to output by Spring Shell. The **execute(...)** method returns an **AbstractCommand**, which is an implementation of Command; the builder has no final **build()** step.

If the command needs to write multiple lines, you can use a Consumer:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
public class ReportListCommandConfiguration {

    @Bean
    Command reportListCommand(ReportService reportService) {
        return Command.builder()
                .name("report list")
                .description("List reports.")
                .execute(context -> {
                    context.outputWriter().println("Available reports:");
                    reportService.findAll().forEach(
                            report -> context.outputWriter().println(report.name())
                    );
                    context.outputWriter().flush();
                });
    }
}
~~~

A Consumer does not return content. The command writes directly via **CommandContext.outputWriter()**.

## 4. Move Options and Arguments into Command

In 3.x, options were declared via **CommandRegistration.OptionSpec**. In 4.x, each option is a **CommandOption**; positional arguments are **CommandArgument**.

Example creating an option with the builder:

~~~java
CommandOption formatOption = CommandOption.with()
        .shortName('f')
        .longName("format")
        .description("Output format.")
        .defaultValue("table")
        .required(false)
        .type(String.class)
        .build();
~~~

Creating a positional argument:

~~~java
CommandArgument reportIdArgument = CommandArgument.with()
        .index(0)
        .description("Report ID.")
        .type(String.class)
        .build();
~~~

Then attach them to Command.Builder:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandArgument;
import org.springframework.shell.core.command.CommandOption;

@Configuration
public class DetailedReportCommandConfiguration {

    @Bean
    Command reportShowCommand(ReportService reportService) {
        CommandOption formatOption = CommandOption.with()
                .shortName('f')
                .longName("format")
                .description("Output format.")
                .defaultValue("table")
                .required(false)
                .type(String.class)
                .build();

        CommandArgument reportIdArgument = CommandArgument.with()
                .index(0)
                .description("Report ID.")
                .type(String.class)
                .build();

        return Command.builder()
                .name("report show")
                .description("Show a report.")
                .group("reports")
                .aliases("rshow")
                .options(formatOption)
                .arguments(reportIdArgument)
                .execute(context -> {
                    CommandOption selectedFormat =
                            context.getOptionByLongName("format");
                    String format = selectedFormat == null
                            || selectedFormat.value() == null
                            ? "table"
                            : selectedFormat.value();

                    CommandArgument selectedId = context.getArgumentByIndex(0);
                    String reportId = selectedId == null
                            ? null
                            : selectedId.value();

                    if (reportId == null || reportId.isBlank()) {
                        return "Report ID is required.";
                    }

                    return reportService.render(reportId, format);
                });
    }
}
~~~

**CommandContext** provides these methods:

| API | Purpose |
|---|---|
| **getOptionByLongName(name)** | Get option by long name |
| **getOptionByShortName(char)** | Get option by short name |
| **getOptionByName(name)** | Get option by long or short name |
| **getArgumentByIndex(index)** | Get argument by position |
| **outputWriter()** | Write content to the shell |
| **parsedInput()** | Read the parsed input structure |
| **commandRegistry()** | Access the current registry |

**CommandOption** and **CommandArgument** hold both the definition and the value for the current invocation. Use **value()** to read the parsed value; do not manually split the command line string inside the command.

**CommandArgument.Builder** does not have a **required** attribute like options do. Specify the appropriate index, type, defaultValue, or variadic flag, and validate missing data before invoking business logic with side effects.

## 5. Notes on Option Names and Arity

Spring Shell 4 limits each option to one short name and one long name. In 3.x, the builder could accept multiple names via methods like **longNames(...)** and **shortNames(...)**. When upgrading, select one short name and one long name as the canonical names.

| 3.x configuration | 4.x configuration |
|---|---|
| **longNames("format", "output-format")** | **longName("format")** |
| **shortNames('f', 'o')** | **shortName('f')** |
| Multiple names for the same option | One short/long name pair |

If legacy scripts use multiple option names, decide on a compatibility approach: update the scripts, add a separate option and normalize to the same business value, or provide a wrapper translating old syntax to new syntax. Do not assume CommandOption 4.x supports a list of names like the old OptionSpec.

Spring Shell 4 also introduces **CommandArgument** and **@Arguments** to describe multi-valued arguments. For programmatic commands, configure arguments with index, type, and variadic flag if needed. Review old commands that used option arity to represent lists; they can be migrated to positional arguments if appropriate for the user syntax.

## 6. Migrating Target Methods, Functions, and Consumers

In 3.x, **CommandRegistration.TargetSpec** had three ways to define a target:

- **method(bean, methodName):** invoke a method on an object.
- **function(...):** receive CommandContext and return a result.
- **consumer(...):** receive CommandContext without returning a result.

In 4.x, the builder provides **execute(Function<CommandContext, String>)** and **execute(Consumer<CommandContext>)**. For handlers that need to return a specific **ExitStatus**, use **AbstractCommand** or implement Command directly.

Example using AbstractCommand:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Configuration
public class ReportExportCommandConfiguration {

    @Bean
    Command reportExportCommand(ReportService reportService) {
        return new AbstractCommand(
                "report export",
                "Export reports.",
                "reports"
        ) {
            @Override
            public ExitStatus doExecute(CommandContext context) {
                try {
                    reportService.exportAll();
                    println("Reports exported.", context);
                    return ExitStatus.OK;
                }
                catch (ReportExportException ex) {
                    println("Unable to export reports.", context);
                    return new ExitStatus(5, "Report export failed");
                }
            }
        };
    }
}
~~~

**AbstractCommand** supports printing content via **println(...)**, handling help options, and returning an ExitStatus from **doExecute(...)**. If complex metadata like options, arguments, aliases, or completion providers is needed, configure via Command.Builder or implement Command appropriately.

## 7. Migrating Metadata and Behavior to the New Builder

Common CommandRegistration attributes can be migrated as follows:

| CommandRegistration 3.x | Command.Builder 4.x | Notes |
|---|---|---|
| **command("report show")** | **name("report show")** | Full command name |
| **description("...")** | **description("...")** | Short description |
| **group("reports")** | **group("reports")** | Display group |
| **hidden()** | **hidden(true)** | Hide command from normal listings |
| **withAlias().command("rshow")** | **aliases("rshow")** | Command aliases |
| **withOption()...** | **options(CommandOption...)** | Declare individual options |
| TargetSpec.function(...) | **execute(Function...)** | Return string result |
| TargetSpec.consumer(...) | **execute(Consumer...)** | Write output via context |
| Availability supplier | **availabilityProvider(...)** | Provide availability status |
| Exception resolver | **exitStatusExceptionMapper(...)** | Map exceptions to ExitStatus |
| Completion provider | **completionProvider(...)** | Command-level completion |

Not every old attribute has a 1:1 mapping. Notably, command-level **interactionMode** was removed in Spring Shell 4: interactive/non-interactive mode is selected at the shell level, not per command.

## 8. Migrating CommandExitCode and CommandExceptionResolver

In 3.x, exit codes and exception handling were split across **CommandExitCode**, **CommandHandlingResult**, and **CommandExceptionResolver**. In 4.x, **ExitStatus** is a record holding a code and description; **ExitStatusExceptionMapper** maps exceptions to ExitStatus.

Example of the new mapper:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.ExitStatus;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
public class CommandErrorConfiguration {

    @Bean
    ExitStatusExceptionMapper reportExceptionMapper() {
        return exception -> {
            if (exception instanceof ReportNotFoundException) {
                return new ExitStatus(4, "Report not found");
            }
            return ExitStatus.EXECUTION_ERROR;
        };
    }
}
~~~

Attach the mapper to the command with the builder:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.exit.ExitStatusExceptionMapper;

@Configuration
public class MappedReportCommandConfiguration {

    @Bean
    Command reportShowCommand(
            ReportService reportService,
            ExitStatusExceptionMapper reportExceptionMapper) {
        return Command.builder()
                .name("report show")
                .exitStatusExceptionMapper(reportExceptionMapper)
                .execute(context -> reportService.render("table"));
    }
}
~~~

Or attach the mapper using the **exitStatusExceptionMapper** attribute on the **@Command** annotation if using the annotation model. Do not keep **CommandExceptionResolver** or **CommandHandlingResult** in 4.x code.

## 9. Migrating CommandCatalog to CommandRegistry

In 3.x, **CommandCatalog** stored **CommandRegistration** instances. Common operations:

~~~java
commandCatalog.register(registration);
commandCatalog.unregister("report show");
Map<String, CommandRegistration> registrations =
        commandCatalog.getRegistrations();
~~~

In 4.x, **CommandRegistry** manages **Command** instances:

~~~java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.stereotype.Component;

@Component
public class ReportCommandManager {

    private final CommandRegistry commandRegistry;

    public ReportCommandManager(CommandRegistry commandRegistry) {
        this.commandRegistry = commandRegistry;
    }

    public void register(Command command) {
        commandRegistry.registerCommand(command);
    }

    public void unregister(Command command) {
        commandRegistry.unregisterCommand(command);
    }
}
~~~

Key methods:

| CommandRegistry API | Purpose |
|---|---|
| **registerCommand(command)** | Register a Command |
| **unregisterCommand(command)** | Unregister a Command |
| **getCommands()** | Get current set of Commands |
| **getCommandByName(name)** | Look up by command name |
| **getCommandByAlias(name)** | Look up by alias |
| **getCommandsByPrefix(prefix)** | Find commands matching a prefix |
| **clearCommands()** | Remove all commands from the registry |

A command is uniquely identified by its name. Before registering a dynamic command, check whether the name is already in use to avoid conflicts. Only call **clearCommands()** if you truly want to remove all commands, including commands registered from the application context.

Do not mutate the collection returned by **getCommands()** to add or remove commands. Use **registerCommand()** and **unregisterCommand()** so the registry updates properly.

## 10. Registering Command Beans at Application Startup

Spring Shell 4 automatically registers **Command** beans in the application context into the registry. Therefore, static commands can be declared as beans:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
public class ReportCommands {

    @Bean
    Command reportListCommand(ReportService reportService) {
        return Command.builder()
                .name("report list")
                .description("List reports.")
                .execute(context -> reportService.listAsText());
    }
}
~~~

In this case, you do not need to call **commandRegistry.registerCommand(...)** again manually. Both declaring a Command bean and manually registering the same object can lead to duplicate registrations or hard-to-follow initialization logic.

The annotation model is also supported: **@Command** methods inside Spring beans. When using Spring Boot, command scanning is auto-configured. For non-Boot applications, use **@EnableCommand** to specify classes containing command annotations.

## 11. Dynamically Registering and Unregistering Commands at Runtime

If a command should appear only when a plugin is enabled, a user logs in, or a feature is authorized, create a Command and register it into the registry when state changes.

~~~java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.stereotype.Component;

@Component
public class PluginCommandManager {

    private final CommandRegistry registry;
    private Command pluginCommand;

    public PluginCommandManager(CommandRegistry registry) {
        this.registry = registry;
    }

    public void enablePlugin() {
        if (registry.getCommandByName("plugin inspect") != null) {
            return;
        }

        pluginCommand = Command.builder()
                .name("plugin inspect")
                .description("Inspect plugin status.")
                .execute(context -> "Plugin is active.");

        registry.registerCommand(pluginCommand);
    }

    public void disablePlugin() {
        if (pluginCommand != null) {
            registry.unregisterCommand(pluginCommand);
            pluginCommand = null;
        }
    }
}
~~~

This is an appropriate replacement for many uses of **CommandCatalog.register/unregister**. Keep a reference to the exact registered Command instance to cleanly unregister it when the plugin is disabled.

If a command always exists but can only run when the user is logged in, you do not necessarily have to add/remove the command. You can use **AvailabilityProvider** to return its availability state. This keeps the command in help and completion while indicating why it cannot run yet.

## 12. Migrating CommandResolver and CommandCatalogCustomizer

**CommandResolver** in 3.x supplied a list of CommandRegistrations whenever the shell needed to resolve commands. The 3.x documentation warned that resolvers were called on every resolution; if slow, the shell would feel sluggish.

In 4.x, there is no direct resolver interface replacement. Choose a strategy based on your need:

| Old need | Strategy in 4.x |
|---|---|
| Static commands known at startup | Declare **Command** beans |
| Commands tied to enabled plugins | Register/unregister via **CommandRegistry** when plugin state changes |
| Commands always present but temporarily unavailable | Use **AvailabilityProvider** |
| Modifying command list at startup | Create Command beans conditionally or register in a lifecycle bean |
| Customizing catalog at startup | Move logic into configuration beans creating Commands or an initialization component using registry |

**CommandCatalogCustomizer** also has no 1:1 equivalent. If the old customizer only added a few static registrations, replace it with **Command** beans. If registration must happen after initialization, inject **CommandRegistry** and call registration methods at the appropriate time.

If the application used **CommandRegistration.BuilderSupplier** or **CommandRegistrationCustomizer** to apply shared metadata, turn those defaults into an application-owned factory/helper. The factory can create a new **Command.Builder**, set shared group, description, or mapper defaults, and return the builder for each bean to finish with **execute(...)**. Create a fresh builder per command to avoid sharing state across configurations.

Do not perform database queries or network calls every time the shell resolves its command list. Load state once or react to events, and update the registry when state changes.

## 13. Do Not Confuse CommandRegistry with CommandCatalog

Both objects hold the set of commands, yet they differ structurally:

| Aspect | CommandCatalog 3.x | CommandRegistry 4.x |
|---|---|---|
| Stored object | CommandRegistration | Command |
| Target definition | Separated in TargetSpec | Inside Command.execute |
| Dynamic registration | register/unregister registration | registerCommand/unregisterCommand |
| Reading list | getRegistrations() | getCommands() |
| Identifier | Name in registration | Unique Command name |
| Resolver | CommandResolver | No direct resolver equivalent |
| Customizer | CommandCatalogCustomizer | Command beans or code using registry |
| Lookup | Catalog/resolver | getCommandByName, getCommandByAlias, getCommandsByPrefix |

In 3.x, **getRegistrations()** returned a copy of the map; modifying that map did not register commands into the catalog. In 4.x, likewise use the registry API to change state rather than trying to modify the returned collection.

## 14. Step-by-Step Migration Roadmap

1. **Locate uses of old APIs:** search for CommandRegistration, CommandCatalog, CommandResolver, CommandCatalogCustomizer, and BuilderSupplier.
2. **Classify commands:** static commands, plugin-driven commands, user-state commands, or configuration-driven commands.
3. **Separate target from registration:** identify whether logic sits in a method, function, or consumer.
4. **Create Command:** migrate name, description, group, help, hidden, aliases, and execution behavior.
5. **Migrate inputs:** convert OptionSpec to CommandOption; add CommandArgument for positional arguments.
6. **Migrate errors:** replace CommandExceptionResolver with ExitStatusExceptionMapper and ExitStatus.
7. **Migrate registry:** replace catalog operations with CommandRegistry.
8. **Replace resolvers/customizers:** use Command beans for startup and registry events for dynamic commands.
9. **Check name conflicts:** verify no two Commands share the same name and aliases do not collide.
10. **Run tests:** verify help, options, arguments, availability, completion, exit status, and register/unregister.
11. **Remove old imports/dependencies:** only after no code references 3.x APIs.

You can use IDE search or ripgrep:

~~~bash
rg "CommandRegistration|CommandCatalog|CommandResolver|CommandCatalogCustomizer|CommandExceptionResolver" src
~~~

After migration, there should be zero matches using old APIs in the upgraded module's source code.

## 15. Testing After Migration

Tests should cover both command definitions and registry lifecycle:

| Scenario | Expected verification |
|---|---|
| Command bean created | Command appears in registry |
| Command.Builder with name and description | Help displays accurate metadata |
| Alias declared | Command can be invoked by alias |
| Option with default value | Default value is applied |
| Positional argument by index | Right value is read from CommandContext |
| Missing argument | Parser rejects or command handles error cleanly |
| AvailabilityProvider returns unavailable | Command does not run and reason is shown |
| Exception mapper | Exception maps to right ExitStatus |
| registerCommand | Command appears in registry |
| unregisterCommand | Command can no longer be found |
| Duplicate name registration | Application handles conflict per chosen policy |
| Old CommandCatalogCustomizer | Equivalent logic migrated to Command beans or registry |
| Old CommandResolver | No resolver performing expensive work on every resolution |

Example registry test:

~~~java
import static org.assertj.core.api.Assertions.assertThat;

import org.junit.jupiter.api.Test;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;

class CommandRegistryMigrationTests {

    @Test
    void registersAndUnregistersCommand() {
        CommandRegistry registry = new CommandRegistry();
        Command command = Command.builder()
                .name("report ping")
                .description("Test command.")
                .execute(context -> "pong");

        registry.registerCommand(command);
        assertThat(registry.getCommandByName("report ping"))
                .isSameAs(command);

        registry.unregisterCommand(command);
        assertThat(registry.getCommandByName("report ping")).isNull();
    }
}
~~~

The test above verifies pure registry behavior. Add integration tests with the Spring context to confirm Command beans are automatically loaded and annotated commands are properly registered in the real application.

## 16. Common Pitfalls

| Symptom | Cause | Fix |
|---|---|---|
| Does not compile after upgrade | Imports still point to org.springframework.shell.command | Switch to org.springframework.shell.core.command |
| Command bean does not appear | Bean is not in application context or excluded from component scan | Check @Bean/@Component and component scanning |
| Calling build() fails | Confusing Command.Builder with CommandRegistration's builder | Call execute(...) to get AbstractCommand |
| Command runs without printing output | Using Consumer without writing to outputWriter | Write via CommandContext.outputWriter() or use Function returning String |
| Cannot retrieve option | Using old getOptionValue API | Use getOptionByLongName/getOptionByName and read value() |
| Cannot retrieve argument | CommandArgument not declared or wrong index | Declare arguments(...) and use getArgumentByIndex |
| Alias does not work | Aliases not migrated from AliasSpec | Use aliases(...) on the builder |
| Secondary option names missing | 4.x only supports one shortName and one longName | Pick a canonical name or handle compatibility separately |
| Exception returns wrong code | Still using CommandExceptionResolver | Use ExitStatusExceptionMapper |
| Command registered twice | Command is both a bean and manually registered | Pick one mechanism for static commands |
| Dynamic command cannot be unregistered | Reference to registered Command not kept | Save instance and pass it back to unregisterCommand |
| Resolver slows down shell | Performing I/O on every resolution | Switch to event-driven registration or availability provider |
| Command no longer distinguishes interactive | Trying to keep old InteractionMode | Choose interactive/non-interactive at the shell level |
| Calling clearCommands loses help/version | Cleared the entire registry | Only unregister commands owned by the feature |

## 17. Migration Completion Checklist

- [ ] Upgraded dependencies to Spring Shell 4 compatible with Spring Boot 4/Spring Framework 7.
- [ ] Replaced CommandRegistration with Command.
- [ ] Replaced CommandRegistration.Builder with Command.Builder.
- [ ] Migrated target functions/consumers to execute(...).
- [ ] Migrated OptionSpec to CommandOption.
- [ ] Migrated positional inputs to CommandArgument where needed.
- [ ] Checked the limit of one short name and one long name per option.
- [ ] Replaced CommandCatalog with CommandRegistry.
- [ ] Static commands are registered as Command beans.
- [ ] Dynamic commands use registerCommand/unregisterCommand.
- [ ] Replaced CommandResolver and CommandCatalogCustomizer according to actual needs.
- [ ] Replaced CommandExceptionResolver with ExitStatusExceptionMapper.
- [ ] Removed command-level InteractionMode.
- [ ] No old API imports or dependencies remain.
- [ ] Tested metadata, options, arguments, aliases, availability, and completion.
- [ ] Tested register/unregister and command name conflicts.
- [ ] Ran integration tests against a real Spring context.

Migrating from CommandRegistration/CommandCatalog to Command/CommandRegistry unifies command definition and execution into a single model. Command beans suit static commands; CommandRegistry suits commands added or removed at runtime. When both cases are migrated properly, the code has fewer intermediate layers and registration behavior is easier to test.

## References

- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide) — command model changes, Command, CommandRegistry, exception mapping, and breaking changes from 3.x to 4.x.
- [Spring Shell 4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) — annotation-based and programmatic command registration, Command beans, and CommandRegistry.
- [Spring Shell 4 API — Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html) — Command execution contract and metadata.
- [Spring Shell 4 API — Command.Builder](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.Builder.html) — building commands, configuring options, arguments, aliases, and execute.
- [Spring Shell 4 API — CommandRegistry](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandRegistry.html) — registerCommand, unregisterCommand, lookup, and listing commands.
- [Spring Shell 4 API — CommandContext](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html) — accessing options, arguments, parsed input, and output writer.
- [Spring Shell 4 API — CommandOption](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html) — option structure and parsed value.
- [Spring Shell 4 API — CommandArgument](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandArgument.html) — positional arguments, type, and variadic support.
- [Spring Shell 4 API — AbstractCommand](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/AbstractCommand.html) — base class for returning ExitStatus and handling help/output.
- [Spring Shell 3.4 — Command Catalog](https://docs.spring.io/spring-shell/reference/3.4-SNAPSHOT/appendices/techintro/commandcatalog.html) — role of CommandCatalog, CommandResolver, and CommandCatalogCustomizer in 3.x.
- [Spring Shell 3.4 — Command Registration](https://docs.spring.io/spring-shell/reference/3.4/appendices/techintro/registration.html) — registration, targets, functions, and consumers in 3.x.
- [Spring Shell 3.4 API — CommandRegistration.Builder](https://docs.spring.io/spring-shell/reference/3.4/api/java/org/springframework/shell/command/CommandRegistration.Builder.html) — old registration builder and specs.
