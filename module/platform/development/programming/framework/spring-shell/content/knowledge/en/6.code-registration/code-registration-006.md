# Command.builder and Command Beans in Spring Shell 4.x

Spring Shell 4.x supports two ways to declare commands: annotating methods on a Spring bean or creating commands via a programmatic API. With the second approach, the application calls `Command.builder()` to describe the command, supplies execution behavior via `execute(...)`, and exposes the result as a Spring bean of type `Command`.

This approach is useful when commands are created from configuration, plugins, integration modules, or application initialization logic. It also lets you define command metadata and behavior directly in Java without creating a dedicated method for every command.

This lesson focuses on the Spring Shell 4.x programmatic API. Examples use the `org.springframework.shell.core.command` package and APIs from the Spring Shell 4.0.4 documentation. Do not confuse 4.x's `Command.builder()` with the 3.x line's `CommandRegistration.builder()`.

## 1. Two Command Registration Models in Spring Shell 4.x

Spring Shell 4.x provides two main approaches:

| Model | How It Is Declared | When It Fits |
|---|---|---|
| Annotation | Mark a method on a Spring bean with `@Command` | Commands with a fixed structure, each mapping to a Java method |
| Programmatic | Create a `Command` object with `Command.builder()` and register it as a bean | Commands needing dynamic description from code, configuration, or module integration |

Annotation example:

```java
@Component
class GreetingCommands {

    @Command(name = "hello")
    public String hello() {
        return "Hello!";
    }
}
```

Programmatic example:

```java
@Bean
Command helloCommand() {
    return Command.builder()
        .name("hello")
        .execute(context -> {
            context.outputWriter().println("Hello!");
        });
}
```

Both approaches produce commands that the shell can invoke. The difference is that the annotation model derives metadata attached to a method, while the programmatic model constructs the command object directly.

## 2. What Is a Command in the 4.x API?

In Spring Shell 4.x, `org.springframework.shell.core.command.Command` is an interface representing a defined command. This interface provides information such as:

- Command name.
- Short description and detailed help instructions.
- Command group.
- Aliases.
- Options and arguments.
- Providers for checking availability and supplying value completion proposals.
- Execution behavior and an `ExitStatus` outcome.

`Command` is a functional interface with an execution method accepting a `CommandContext`. The context object provides data for the current invocation, the registry, and input/output facilities.

`Command.Builder` is a builder nested inside the `Command` interface. The entry point is:

```java
Command.builder()
```

The builder lets you set the name, description, group, help, aliases, options, arguments, and providers. When you call `execute(...)`, the builder produces a concrete command. This API returns an `AbstractCommand`, an implementation of `Command`, so it can be returned directly from a `@Bean` method with return type `Command`.

> With `Command.Builder`, do not call `.build()` after `.execute(...)`. This differs from other Spring builders: the `execute(...)` method completes the command definition and returns the command object.

## 3. Creating a Simple Command with Command.builder()

The first example creates a `hello` command and writes output to the shell:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;

@Configuration
class ShellCommandConfiguration {

    @Bean
    Command helloCommand() {
        return Command.builder()
            .name("hello")
            .description("Display a greeting")
            .group("Greeting")
            .execute(context -> {
                context.outputWriter().println("Hello from Spring Shell 4!");
            });
    }
}
```

Explanation:

- `@Configuration` declares a Spring configuration class.
- `@Bean` registers the object returned by the method into the ApplicationContext.
- The `Command` return type tells Spring Shell this bean is a command.
- `name("hello")` sets the name the user types.
- `description(...)` provides the description shown in help.
- `group("Greeting")` categorizes the command.
- `execute(...)` defines the work performed when the command is invoked.

After the application starts, the user can run:

```text
hello
```

Output:

```text
Hello from Spring Shell 4!
```

Command beans are discovered by Spring Shell via the ApplicationContext. In a Spring Boot application, you do not need to write separate registration logic for each `Command` bean.

## 4. Registering Command Beans and the Role of CommandRegistry

At startup, Spring Shell collects commands defined in the ApplicationContext and adds them to `CommandRegistry`. The registry holds the set of commands the shell can route and execute.

Typical registration flow:

```text
Spring ApplicationContext starts
              |
              v
Create beans of type Command
              |
              v
Spring Shell collects Command beans
              |
              v
CommandRegistry stores commands
              |
              v
Parser receives command name typed by user
              |
              v
Registry looks up matching command
              |
              v
Shell executes command
```

You can declare multiple command beans in the same configuration class:

```java
@Configuration
class ShellCommandConfiguration {

    @Bean
    Command helloCommand() {
        return Command.builder()
            .name("hello")
            .description("Display a greeting")
            .execute(context -> {
                context.outputWriter().println("Hello!");
            });
    }

    @Bean
    Command versionCommand(AppVersion appVersion) {
        return Command.builder()
            .name("app version")
            .description("Display application version")
            .execute(context -> {
                context.outputWriter().println(appVersion.value());
            });
    }
}
```

Spring manages the lifecycle of these beans. Application dependencies can be injected directly into `@Bean` methods, such as `AppVersion` in the second command.

In Spring Boot, Spring Shell's auto-configuration sets up the registry and populates it with command beans. If the application does not use Spring Boot, configure command discovery according to the Spring Shell 4.x documentation; having `Command` beans in the context still requires a properly initialized runtime and registry.

## 5. Declaring Metadata with Builder

The builder provides methods to describe the command interface:

| Method | Meaning |
|---|---|
| `name(String)` | Primary command name |
| `description(String)` | Short description |
| `help(String)` | Detailed usage instructions |
| `group(String)` | Help group |
| `aliases(String...)` | Alternative names |
| `hidden(boolean)` | Hides the command from standard help listings |
| `options(CommandOption...)` | Declares options |
| `arguments(CommandArgument...)` | Declares positional arguments |
| `availabilityProvider(...)` | Checks whether the command can run in the current state |
| `completionProvider(...)` | Provides completion suggestions |
| `exitStatusExceptionMapper(...)` | Maps exceptions to exit statuses |

Example declaring fuller metadata:

```java
@Bean
Command projectListCommand() {
    return Command.builder()
        .name("project list")
        .description("List projects")
        .help("Display existing projects in the system.")
        .group("Project")
        .aliases("projects", "pl")
        .execute(context -> {
            context.outputWriter().println("Project list");
        });
}
```

Users can invoke the command via its primary name or an alias:

```text
project list
projects
pl
```

Aliases point to the same command and execution behavior. Keep a clear primary name and only add aliases when genuinely needed.

## 6. Declaring Options with CommandOption

Programmatic commands do not accept Java parameters directly like annotated commands. Instead, declare options with `CommandOption`, attach them to the builder, and read values from `CommandContext` at execution time.

Example command `hello --name Linh`:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandOption;

@Configuration
class GreetingCommandConfiguration {

    @Bean
    Command greetingCommand() {
        CommandOption nameOption = CommandOption.with()
            .longName("name")
            .description("Name of the person to greet")
            .required(false)
            .defaultValue("world")
            .type(String.class)
            .build();

        return Command.builder()
            .name("hello")
            .description("Greet a person")
            .options(nameOption)
            .execute(context -> {
                CommandOption option = context.getOptionByLongName("name");
                String name = option == null || option.value() == null
                    ? "world"
                    : option.value();

                context.outputWriter().println("Hello, " + name + "!");
            });
    }
}
```

Users can run:

```text
hello
hello --name Linh
```

Corresponding output:

```text
Hello, world!
Hello, Linh!
```

Key parts:

1. `CommandOption.with()` creates a builder for an option.
2. `longName("name")` defines the long name `--name`.
3. `required(false)` allows omitting the option.
4. `defaultValue("world")` sets the default value.
5. `type(String.class)` specifies the data type.
6. `build()` finalizes the `CommandOption` object.
7. `options(nameOption)` attaches the option to the command.
8. `getOptionByLongName("name")` retrieves the option during the current execution.

Notice the difference between the two builders: `CommandOption.Builder` has a `build()` method, whereas `Command.Builder` finalizes the command through `execute(...)`.

## 7. Reading Data from CommandContext

`CommandContext` represents the context of a single command invocation. Common members include:

| Member | Purpose |
|---|---|
| `outputWriter()` | Writes output to the shell |
| `inputReader()` | Reads input from the interactive interface |
| `getOptionByLongName(name)` | Retrieves an option by long name |
| `getOptionByShortName(char)` | Retrieves an option by short name |
| `getOptionByName(name)` | Retrieves an option by long or short name |
| `getArgumentByIndex(index)` | Retrieves an argument by position |
| `commandRegistry()` | Accesses the current registry |
| `parsedInput()` | Accesses input already parsed by the parser |

Example writing output:

```java
.execute(context -> {
    context.outputWriter().println("Processing...");
    context.outputWriter().flush();
})
```

Use `outputWriter()` provided by Spring Shell so output goes through the shell's terminal stream. Avoid defaulting to `System.out` inside commands if you want testability or replaceable output targets.

For options, `CommandContext` supplies the `CommandOption` bound to the current invocation. Retrieved values may require handling nulls or defaults depending on option configuration. For positional arguments, use `getArgumentByIndex(0)`, `getArgumentByIndex(1)` and check results before accessing them.

## 8. Two Ways to Write Execute Behavior

`Command.Builder` supports two common execution styles:

**Consumer accepting CommandContext:** suitable when you want to write one or more lines of output explicitly.

```java
return Command.builder()
    .name("status")
    .execute(context -> {
        context.outputWriter().println("Application is running");
    });
```

**Function accepting CommandContext and returning String:** suitable for simple commands with a single text result.

```java
return Command.builder()
    .name("status")
    .execute(context -> "Application is running");
```

In the Consumer form, code writes output via the writer itself. In the Function form, the returned string is handled by the command adapter for display. Choose one approach matching the command's output contract; avoid both writing to the writer and returning a string containing the same result, as users may see duplicate output.

If you need explicit control over `ExitStatus`, error handling, or more complex execution logic, you can extend `AbstractCommand` and override `doExecute(CommandContext)`.

Example:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.core.command.AbstractCommand;
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandContext;
import org.springframework.shell.core.command.ExitStatus;

@Bean
Command healthCommand() {
    return new AbstractCommand("health", "Check application health") {
        @Override
        public ExitStatus doExecute(CommandContext context) {
            println("Application is healthy", context);
            return ExitStatus.OK;
        }
    };
}
```

`AbstractCommand` provides utilities for printing messages and handling help options. This is an alternative when a command needs tighter control over execution flow; for simple commands, the builder is usually more concise.

## 9. Dynamically Registering and Unregistering Commands with CommandRegistry

Command beans are typically created when the ApplicationContext starts. In some applications, the command list also changes based on modules, plugins, or runtime state. In such cases, you can use `CommandRegistry` to register or unregister commands while the application is running.

Illustrative example:

```java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.stereotype.Component;

@Component
class PluginCommandManager {

    private final CommandRegistry registry;
    private Command pluginStatusCommand;

    PluginCommandManager(CommandRegistry registry) {
        this.registry = registry;
    }

    public void registerPluginCommand() {
        if (pluginStatusCommand != null) {
            return;
        }

        pluginStatusCommand = Command.builder()
            .name("plugin status")
            .description("Display plugin status")
            .execute(context -> {
                context.outputWriter().println("Plugin is active");
            });

        registry.registerCommand(pluginStatusCommand);
    }

    public void unregisterPluginCommand() {
        if (pluginStatusCommand == null) {
            return;
        }

        registry.unregisterCommand(pluginStatusCommand);
        pluginStatusCommand = null;
    }
}
```

In this example:

- `CommandRegistry` is injected from the Spring context.
- The command is built using the same `Command.builder()` as when declaring a bean.
- `registerCommand(...)` adds the command to the active command set.
- `unregisterCommand(...)` removes that command from the registry.
- The manager retains a reference to the registered command so it can remove the exact object.

The command name is the unique identifier in the registry. Before dynamically registering a command, the application should check for name collisions and manage plugin lifecycles clearly. Do not re-register the same command repeatedly every time a user triggers an operation.

Dynamic registration should only be used when the command list genuinely needs to change at runtime. For fixed commands, declaring `@Bean Command` lets Spring manage lifecycles and dependencies more simply.

## 10. Choosing a Command Bean or CommandRegistry?

The two mechanisms serve different stages:

| Need | Approach |
|---|---|
| Command always exists at application startup | Declare `@Bean Command` |
| Command needs dependencies from Spring | Inject dependencies into the `@Bean` method or command-managing bean |
| Many fixed commands | Declare multiple `Command` beans |
| Command appears when a plugin is enabled | Build the command and call `registerCommand` |
| Command must disappear when a plugin stops | Call `unregisterCommand` with the registered command |
| Need to inspect the current list of commands | Use `getCommands()` or query by name/prefix |

In Spring Shell 4.x, `CommandRegistry` is used by Spring Shell to hold known commands. The registry is populated automatically from command beans in the ApplicationContext. The application only needs to interact directly with the registry when there is a requirement to mutate the command list at runtime.

## 11. Common Pitfalls

**Confusing Command.builder() with CommandRegistration.builder().** `CommandRegistration` belongs to the programmatic API of Spring Shell 3.x lines. In 4.x, the command model is built with `Command.builder()`, `CommandOption`, and `CommandArgument`.

**Calling build() on Command.Builder.** The `Command` builder does not end with `build()`. Calling `execute(...)` produces the `AbstractCommand` object implementing `Command`. Only `CommandOption.Builder` and `CommandArgument.Builder` have `build()`.

**Declaring a bean with the wrong type.** A `@Bean` method should return `Command` or an implementation of it. Returning an incomplete builder will not create a command bean that the registry can execute.

**Forgetting the command name.** Set `name` explicitly so the command is easily recognizable and does not rely on variable or configuration method names.

**Reading an option without checking for null.** An option may not be passed if it is not required. Handle default values and null checks before using it.

**Using System.out instead of outputWriter.** Using the writer in `CommandContext` ensures commands integrate with shell output and simplifies testing.

**Registering commands with duplicate names.** The registry identifies commands by name. Ensure unique names and remove the old command before replacing it.

**Creating dynamic commands without lifecycle management.** If a plugin stops while its command stays in the registry, users might invoke an inactive command. Unregister commands when a module or plugin shuts down.

**Putting overly long business logic in lambdas.** The builder only defines the CLI interface and adapter. Call application services from lambdas so business logic can be reused and tested independently.

## 12. Checklist When Creating Command Beans

- [ ] Use the Spring Shell 4.x `org.springframework.shell.core.command.Command` API.
- [ ] Build commands with `Command.builder()`.
- [ ] Set a clear and unique `name`.
- [ ] Provide `description`, `help`, `group`, and aliases when needed.
- [ ] Declare options and arguments with appropriate data types, required flags, and defaults.
- [ ] Read runtime inputs via `CommandContext`.
- [ ] Write output via `outputWriter()` or return a string using exactly one approach.
- [ ] Return an appropriate status if using `AbstractCommand`.
- [ ] Expose fixed commands in the ApplicationContext as `Command` beans.
- [ ] Interact directly with `CommandRegistry` only when registering or unregistering commands at runtime.
- [ ] Verify command names and aliases do not collide.
- [ ] Separate business logic from execution lambdas so it remains reusable.

## 13. Official References

- [Spring Shell 4 — Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html): annotation and programmatic models, declaring `Command` beans, and the role of the registry.
- [Spring Shell 4 — Command API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.html): `Command` interface, `Command.builder()`, and execution methods.
- [Spring Shell 4 — Command.Builder API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/Command.Builder.html): metadata attributes and the two `execute(...)` overloads.
- [Spring Shell 4 — AbstractCommand API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/AbstractCommand.html): base class and `doExecute(...)` method.
- [Spring Shell 4 — CommandOption API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandOption.html): declaring options with the builder.
- [Spring Shell 4 — CommandContext API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandContext.html): data for a command invocation.
- [Spring Shell 4 — CommandRegistry API](https://docs.spring.io/spring-shell/reference/api/org/springframework/shell/core/command/CommandRegistry.html): looking up, registering, and unregistering commands.
- [Spring Shell v4 Migration Guide](https://github.com/spring-projects/spring-shell/wiki/v4-migration-guide): programmatic API changes from 3.x to 4.x.

In Spring Shell 4.x, `Command.builder()` creates commands programmatically; declare that object as a bean of type `Command` so Spring Shell automatically adds it to the registry. Direct interaction with `CommandRegistry` is only needed when the application must change commands at runtime. This organization keeps clear boundaries between CLI interface definitions, bean lifecycles, and application business logic.
