# Command, CommandRegistry, and AbstractCommand in the 4.x Architecture

## 1. The Big Picture

In Spring Shell 4.x, a command is modeled as an object with a name, description, parameters, execution capability, and exit status. These objects are collected in **CommandRegistry** so the shell can look up commands by name or alias, provide help and completion suggestions, and execute commands entered by users.

There are two common ways to create commands:

- **Annotation-based declaration:** annotate a method inside a Spring bean with **@Command**. Spring Shell generates the integration so the method behaves as a command.
- **Programmatic declaration:** create an object implementing **Command**, typically via **Command.builder()** or by extending **AbstractCommand**.

The three components in the title have clear responsibilities:

| Component | Responsibility |
|---|---|
| **Command** | Contract describing a command and how it executes within a CommandContext. |
| **CommandRegistry** | Stores and looks up commands known to the shell application; supports registering and unregistering at runtime. |
| **AbstractCommand** | Base class implementing Command, providing metadata and shared utilities so subclasses can focus on execution logic. |

High-level processing flow:

~~~mermaid
flowchart LR
    A[@Command method] --> D[Command object]
    B[Command.builder] --> D
    C[AbstractCommand subclass] --> D
    D --> R[CommandRegistry]
    U[User input] --> P[CommandParser]
    R --> P
    P --> E[CommandExecutor]
    E --> X[Command.execute CommandContext]
    X --> S[ExitStatus]
    S --> O[ShellRunner / process]
~~~

The diagram illustrates responsibilities at a conceptual level. How a command is created may differ, but once registered, the shell works against the same Command contract.

## 2. Command: The Command Execution Contract

In Spring Shell 4.x, **org.springframework.shell.core.command.Command** is a functional interface. Its core execution method is:

~~~java
ExitStatus execute(CommandContext commandContext) throws Exception;
~~~

This means a command receives **CommandContext** as its execution context and returns an **ExitStatus**. The context provides information for the current invocation, including parsed input, the registry, an input reader, and a writer for printing output.

Besides the execute method, Command provides default properties to describe a command:

- **name:** the command name used when a user invokes the command.
- **description:** a short description, typically displayed in help listings.
- **help:** more detailed usage instructions.
- **group:** the command group used to organize the command list.
- **aliases:** alternative names that can be used to invoke the same command.
- **options and arguments:** declarations of named options and positional arguments.
- **availabilityProvider:** determines whether the command is currently available to execute.
- **completionProvider:** supplies input completion suggestions.
- **hidden:** indicates whether the command should appear in standard help listings.

Command is an execution-layer contract. It does not require being written as a specific concrete class: you can use the builder, a subclass, or an adapter created by the framework from an annotated method.

### CommandContext and ExitStatus

**CommandContext** is the context of a single command invocation. In a programmatically created command, you can use the context to read parsed data and write output:

~~~java
commandContext.outputWriter().println("Processing complete");
~~~

Do not create a global writer or write directly to the console everywhere. Using the writer supplied by the context ensures the command works with the shell's output mechanism and makes testing easier.

**ExitStatus** represents the execution outcome of a command. A common value is **ExitStatus.OK** when an operation succeeds. This status is structured result data for the shell or runner to process next; text printed to the screen and the exit status are two separate concepts. A command could print an error message and still return a success status if the developer chose the wrong convention, so design success and failure branches deliberately.

## 3. Creating Commands with Command.Builder

For short commands, **Command.builder()** is a direct and concise way to declare them. The builder allows configuring the name, description, group, help text, aliases, options, arguments, availability provider, completion provider, and exception handling. After configuring, call one of the **execute(...)** overloads to produce the command object.

Example declaring a command to list products:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
class InventoryCommandConfiguration {

    @Bean
    Command inventoryListCommand() {
        return Command.builder()
                .name("inventory list")
                .description("List products in inventory")
                .group("Inventory")
                .help("Display the list of products currently in inventory.")
                .execute(context -> {
                    context.outputWriter().println("SKU-001  Keyboard");
                    context.outputWriter().println("SKU-002  Mouse");
                });
    }
}
~~~

In this example, the overload accepting **Consumer<CommandContext>** is used because the command only needs to write output. The builder returns an **AbstractCommand** instance, which implements **Command**, so the bean return type can be declared as Command. This API does not require an additional build() call.

When you need to return a string result, you can use the overload accepting **Function<CommandContext, String>**:

~~~java
@Bean
Command inventoryStatusCommand() {
    return Command.builder()
            .name("inventory status")
            .description("View inventory status")
            .execute(context -> "Inventory is operating normally");
}
~~~

The builder suits commands with simple logic whose metadata is declared right where the command is created. As logic grows, move business rules into a separate service and call that service from the command to keep the CLI layer thin and easy to test.

## 4. CommandRegistry: The Shell's Command Catalog

**org.springframework.shell.core.command.CommandRegistry** is the class that manages the set of commands available to the shell. In the Spring Shell 4.0.4 API, this is a concrete class rather than an interface. When declared as a Spring bean, the registry is automatically populated by Spring with commands present in the application context once singletons are initialized. The registry also supports adding and removing commands at runtime.

Commonly used methods:

| Method | Purpose |
|---|---|
| **getCommands()** | Retrieves the currently available set of commands. |
| **getCommandByName(name)** | Looks up a command by name; may return null if not found. |
| **getCommandByAlias(name)** | Looks up a command via an alias. |
| **getCommandsByPrefix(prefix)** | Retrieves commands whose names start with a prefix. |
| **registerCommand(command)** | Registers a command while the application is running. |
| **unregisterCommand(command)** | Unregisters a command. |
| **clearCommands()** | Removes all commands from the registry. |

The name is the command's identifier in the registry. Therefore, choose clear names and avoid registering two commands with the same name. An alias is merely an alternative way to invoke a command, not an independent business command.

### Automatic Registration from the Spring Context

For commands declared as Spring beans, Spring Shell places them into the registry automatically. The previous example returns a bean of type Command, so the application does not need to call registerCommand manually for that bean.

With the annotation model, Spring Shell 4.x detects methods annotated with **@Command** inside a Spring-managed bean:

~~~java
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.annotation.Command;
import org.springframework.stereotype.Component;

@Component
class InventoryCommands {

    @Command(
            name = "inventory count",
            description = "Count products in inventory",
            group = "Inventory")
    public void count(CommandContext context) {
        context.outputWriter().println("Total products: 2");
    }
}
~~~

In a Spring Boot application, auto-configuration automatically enables command scanning. Spring applications without Boot need to enable discovery using **@EnableCommand** on a configuration class. Whether declared via annotations or the API, once created, commands are added to the registry so the shell can look them up and execute them.

### Dynamic Registration and Unregistration

Dynamic registration is useful when the set of available commands depends on application state, user permissions, or a feature enabled after startup. For example, adding a diagnostic command only when an operator turns on support mode:

~~~java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.stereotype.Component;

@Component
class DiagnosticsCommandManager {

    private final CommandRegistry registry;
    private Command diagnosticsCommand;

    DiagnosticsCommandManager(CommandRegistry registry) {
        this.registry = registry;
    }

    public void enableDiagnostics() {
        if (diagnosticsCommand != null) {
            return;
        }

        diagnosticsCommand = Command.builder()
                .name("system diagnostics")
                .description("Display diagnostic information")
                .execute(context -> {
                    context.outputWriter().println("Diagnostic mode is enabled");
                });

        registry.registerCommand(diagnosticsCommand);
    }

    public void disableDiagnostics() {
        if (diagnosticsCommand == null) {
            return;
        }

        registry.unregisterCommand(diagnosticsCommand);
        diagnosticsCommand = null;
    }
}
~~~

This code retains the exact registered command instance so that the same instance can be passed when unregistering. Null checks prevent duplicate registration when the feature is already enabled or unregistering when the command does not exist yet. In a real application, these two methods should be invoked from an appropriate control flow, such as after verifying permissions or toggling a feature.

Do not call registerCommand for a command bean that is already auto-loaded by the registry, as doing so can cause duplicate registrations or name conflicts. Use automatic bean registration for commands that exist throughout the application's lifecycle; use dynamic registration when commands genuinely appear or disappear based on runtime state.

## 5. AbstractCommand: Base Class for Custom Commands

**AbstractCommand** is an abstract class implementing **Command**. It holds metadata such as name, description, group, help content, and hidden status, while providing shared utilities for creating commands.

Its constructors accept different levels of metadata:

- **AbstractCommand(name, description)**: declares name and short description.
- **AbstractCommand(name, description, group)**: adds the command group.
- **AbstractCommand(name, description, group, help)**: adds detailed help instructions.
- **AbstractCommand(name, description, group, help, hidden)**: adds the hidden flag.

Subclasses must implement **doExecute(CommandContext)** and return an **ExitStatus**. When the shell calls **execute(CommandContext)**, the base class implementation provides the common execution path; command-specific logic resides in doExecute. AbstractCommand also provides helpers such as **println(message, commandContext)** to write messages and **isHelp(option)** to detect help options. These helpers reduce boilerplate when writing custom commands.

Example of creating a product-counting command with AbstractCommand:

~~~java
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

class InventoryCountCommand extends AbstractCommand {

    InventoryCountCommand() {
        super(
                "inventory count",
                "Count products in inventory",
                "Inventory",
                "Count products currently in inventory and print the total.",
                false);
    }

    @Override
    public ExitStatus doExecute(CommandContext commandContext) {
        println("Total products: 2", commandContext);
        return ExitStatus.OK;
    }
}
~~~

For Spring to manage and auto-register this object, you can define a bean returning Command:

~~~java
@Bean
Command inventoryCountCommand() {
    return new InventoryCountCommand();
}
~~~

In a real application, the command class can receive services via its constructor and invoke them inside doExecute. The example above only illustrates the inheritance structure; the count data is hardcoded to keep the focus on the execution contract.

### When to Use AbstractCommand?

Consider AbstractCommand when a command needs to:

- Customize execution at a low level, working directly with CommandContext.
- Control the exact ExitStatus returned after processing.
- Reuse a shared base class across multiple custom-built commands.
- Use the output printing and help-option handling helpers provided by the base class.

For commands that simply print a string or perform a brief action, Command.Builder usually requires less code. You do not need to extend AbstractCommand just to leverage Spring dependency injection; both builder-created Command beans and AbstractCommand subclasses can be declared in the Spring context.

## 6. Comparing the Three Approaches

| Criterion | Command.Builder | AbstractCommand | @Command Annotation |
|---|---|---|---|
| Definition style | Configures an object with a builder | Creates a subclass and overrides doExecute | Annotates a method in a Spring bean |
| Execution body | Consumer or Function lambda | doExecute method | Java method body |
| Level of control | Sufficient for simple to moderate commands | High, suited for deeply customized commands | Focused on method signature and annotation metadata |
| Registration | Declared as a Command bean or registered dynamically | Declared as a Command bean or registered dynamically | Spring Shell discovers methods on beans |
| Best suited when | Command is concise and logic can be delegated to a service | Custom execution logic or a reusable base class is needed | Declaring commands in Spring's declarative style is preferred |

All three approaches converge on the Command contract and registry. They can be combined within one application, though you should stay consistent across commands of the same style to keep the codebase readable and maintainable for your team.

## 7. Key Changes When Moving from Spring Shell 3.x to 4.x

Spring Shell 4.x changes the command model substantially. When reading older examples, always check the version before copying code.

| Spring Shell 3.x | Spring Shell 4.x |
|---|---|
| Legacy annotations like **@ShellComponent**, **@ShellMethod**, **@ShellOption** | Uses **@Command**, **@Option**, **@Argument**, and new annotations in the command.annotation package. |
| Command used to be a marker interface in the legacy model | Command is a functional interface with an execute method returning ExitStatus. |
| CommandCatalog and CommandRegistration were concepts in the old registration API | CommandRegistry manages Command objects. |
| Declaring commands with the old registration API | Uses Command.builder(), Command beans, or AbstractCommand. |

**@ShellComponent**, **@ShellMethod**, and **@ShellOption** were removed in Spring Shell 4.x. An upgraded application must switch to the new annotations rather than keeping old imports. In the new annotation model, **@Command** is placed on methods; the enclosing class must be a Spring bean. Placing **@Command** at the class level to group commands is no longer supported; use **@CommandGroup** when declaring a shared prefix and group for multiple commands in the same class.

The programmatic model also changed: instead of building CommandRegistration and registering it in CommandCatalog as before, create a Command and let Spring register the bean automatically or use CommandRegistry to add/remove commands at runtime. Read the migration guide for your exact version before migrating commands with custom completion, availability, or exception mapping.

## 8. Common Design Mistakes

**Duplicate command registration:** a command declared as a bean is auto-loaded by the registry. Calling registerCommand a second time without a clear reason can cause name conflicts or confusing state.

**Using aliases as new business commands:** an alias is just an alternative name to invoke the same command. If two operations have different rules or outcomes, declare two separate commands with distinct names.

**Putting all business logic in a lambda or doExecute:** a command is the boundary layer interacting with the terminal. Let services enforce business rules while the command handles receiving input, calling services, and presenting results.

**Ignoring ExitStatus:** printing a success or error message on the terminal does not automatically determine the process outcome. For commands used in scripts, return an appropriate status and verify how the runner translates that status into an exit code.

**Unregistering the wrong object:** when registering dynamically, retain a reference to the registered Command object so you can pass it back to unregisterCommand. Looking up a command by name or constructing a new instance does not guarantee it matches the registered object.

**Using 3.x examples in a 4.x project:** packages, annotations, and registration mechanisms changed. Verify imports and APIs against the Javadoc for the Spring Shell 4.x version your project uses.

## 9. Selection and Implementation Workflow

When adding a new command, you can follow this sequence:

1. Define the command name, description, group, options, and arguments needed by users.
2. Choose the definition style: annotations for Spring bean methods, the builder for concise commands, or AbstractCommand for deeply customized execution.
3. Place business logic in services and keep the command focused on input/output.
4. Register the command as a Spring bean if it always exists; use CommandRegistry when the command must be added or removed based on runtime state.
5. Check names and aliases to avoid duplicates, and provide meaningful descriptions and help text.
6. Test command lookup, input parsing, output, exit status, and behavior when the command is unavailable.

## Conclusion

In Spring Shell 4.x, Command is the execution contract, CommandRegistry manages the command catalog, and AbstractCommand is the base class for implementing that contract with built-in utilities. Command.Builder fits short commands, AbstractCommand fits deep customization, and the @Command annotation fits declarative Spring bean definitions. Understanding the boundaries among these three components helps you design consistent commands, register them with the right lifecycle, and clearly control execution outcomes.

## References

- [Spring Shell 4.x – Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html)
- [Spring Shell 4.x API – Command](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html)
- [Spring Shell 4.x API – CommandRegistry](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandRegistry.html)
- [Spring Shell 4.x API – AbstractCommand](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/AbstractCommand.html)
- [Spring Shell – v4 migration guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide)
