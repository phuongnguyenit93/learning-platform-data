# CommandRegistration and CommandCatalog in the 3.x Architecture

In Spring Shell 3.x, a CLI command is described by metadata and bound to a command handler. `CommandRegistration` represents a single command's definition; `CommandCatalog` manages the collection of those definitions so that shell components can look them up and use them consistently. Together, these two concepts decouple command declaration from the command parsing and execution pipeline.

This lesson belongs to the **Versions and Architecture** chapter of Spring Shell. It focuses on how the two components collaborate in the 3.x architecture and how to declare a command in Java.

After this lesson, you will be able to:

- Explain the roles of `CommandRegistration` and `CommandCatalog`.
- Identify what metadata belongs to a command registration.
- Describe the path from a command definition to handler invocation.
- Create a command registration using the builder and know when to use annotation-based declaration instead.

## Context: A Command as a Structured Definition

A Spring Shell application typically has many commands, such as `user list`, `user create`, or `report export`. Each command has a name, description, group, parameters, options, and corresponding handler. If each shell component discovered this information independently, input parsing, help rendering, and auto-completion could become inconsistent.

Spring Shell 3.x provides an explicit command registration model:

- **Defining a command:** `CommandRegistration` holds the information required to identify, parse, and invoke a command.
- **Managing definitions:** `CommandCatalog` collects and supplies command registrations to any component that needs them.
- **Processing input:** the parser relies on registered metadata to resolve the command and interpret arguments and options.
- **Executing:** the target attached to the registration is invoked after input has been parsed into an execution context.

The key idea is that command names, descriptions, and parameter structures are modeled as structured data. The parser, help facility, and completion engine can rely on the same definition rather than maintaining separate descriptions.

## CommandRegistration: Definition of a Command

`CommandRegistration` represents a specific command in the application. You can think of it as the complete descriptor that tells Spring Shell what name invokes the command, how it receives input, and which component handles execution.

Depending on the command's needs, a registration can describe the following groups of information:

| Information Group | Meaning |
| --- | --- |
| Command name | The name users type in the shell to invoke the command. |
| Description and group | Content that helps categorize the command and display it in help output. |
| Arguments and options | Names, data types, descriptions, required flags, and attributes governing how input is accepted. |
| Target | The function or consumer that handles the command after input is parsed. |

In Spring Shell 3.x, the usual way to create this object is via the `CommandRegistration.builder()` builder. The builder lets you describe the command, declare each option or argument, and then attach the execution target.

### Example: Registering the `greet` Command

The following example declares a command that accepts a `--name` option and returns a greeting:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.shell.command.CommandRegistration;

@Configuration
class GreetingCommands {

    @Bean
    CommandRegistration greetCommand() {
        return CommandRegistration.builder()
            .command("greet")
            .description("Send a greeting to someone")
            .withOption()
                .longNames("name")
                .shortNames('n')
                .description("Name of the greeting recipient")
                .required()
                .type(String.class)
                .and()
            .withTarget()
                .function(ctx -> "Hello " + ctx.getOptionValue("name"))
                .and()
            .build();
    }
}
```

Once the application starts and the registration is added to the catalog, users can invoke the command with the declared option, for example:

```text
shell:> greet --name Lan
Hello Lan
```

In this example:

1. `.command("greet")` sets the command name.
2. `.description(...)` provides a description for the command.
3. `.withOption()` starts declaring an option. `longNames("name")` and `shortNames('n')` specify two ways to write the option.
4. `.required()` indicates that the option must be present when invoking the command; `.type(String.class)` declares the data type accepted by the option.
5. `.withTarget().function(...)` attaches the handler function. The function receives the context prepared by Spring Shell and reads the option value using its declared name.
6. `.build()` finishes building the `CommandRegistration`.

Calls to `and()` close the current option or target configuration section and return to the outer builder to continue configuring the registration. When adding multiple options, each option is declared in its own `withOption()` block.

This example focuses on a single option to keep the structure clear. For production commands, declare full descriptions, data types, required flags, and value-parsing rules matching the CLI contract users expect.

## CommandCatalog: Collection of Registered Commands

`CommandCatalog` manages the application's command registrations. If `CommandRegistration` answers "how is a command defined?", then `CommandCatalog` answers "what commands exist in the application right now, and where do other components look up those definitions?".

In a Spring Shell application, the catalog acts as the central access point for command definitions. Registrations are supplied to the catalog through Spring Shell's configuration and registration mechanism. When the application provides command registrations as Spring beans, the framework collects those definitions during application configuration.

The catalog is important in several respects:

- **Aggregation:** manages multiple command registrations within a single application.
- **Lookup:** provides command information to components that need to match a command against input.
- **Metadata consistency:** maintains a single source of definitions so features like command parsing, help, and auto-completion rely on the same registered information.
- **Separation of concerns:** command business logic does not need to maintain the full list of commands in the application.

The catalog does not replace the parser and does not directly contain all business logic. The catalog manages definitions; the parser interprets input according to those definitions; the target carries out the command's work.

## How the Two Components Collaborate in the Execution Flow

The overall flow of a command in a Spring Shell 3.x application can be described as follows:

```mermaid
flowchart TD
    A[CommandRegistration is created] --> B[CommandCatalog manages registrations]
    C[User enters command] --> D[Parser looks up definition in catalog]
    B --> D
    D --> E[Parse arguments and options]
    E --> F[Create invocation context]
    F --> G[Invoke registration target]
    G --> H[Return result or perform action]
    B --> I[Metadata for help and auto-completion]
```

You can read this flow step by step:

1. **Definition:** the application creates a `CommandRegistration` using the builder or via a command declaration mechanism supported by Spring Shell.
2. **Registration:** definitions are added to `CommandCatalog` during application configuration.
3. **Input:** the user enters a command name along with arguments and options at the shell prompt.
4. **Parsing:** the parser uses the catalog to locate the matching registration, then interprets tokens according to the command's metadata.
5. **Context creation:** input values are converted into a context so the target can access them by declared option or argument name.
6. **Execution:** the target attached to the registration is invoked. The result is handled according to the target type and the application's output configuration.

Help and auto-completion also rely on command metadata. For instance, a command description helps users understand a command's purpose; option names and descriptions tell them which values can be passed. Therefore, declaring accurate metadata in a registration has value beyond the moment the handler is invoked.

## Annotation-Based Declaration vs. CommandRegistration

Spring Shell supports declaring commands with annotations, such as `@ShellComponent` and `@ShellMethod`. This approach works well when commands map directly to Java methods and you want concise declarations.

```java
import org.springframework.shell.standard.ShellComponent;
import org.springframework.shell.standard.ShellMethod;
import org.springframework.shell.standard.ShellOption;

@ShellComponent
class GreetingAnnotationCommands {

    @ShellMethod(key = "greet", value = "Send a greeting to someone")
    String greet(@ShellOption("--name") String name) {
        return "Hello " + name;
    }
}
```

Both declaration approaches solve the same need in two different styles:

| Criterion | Annotations | `CommandRegistration` |
| --- | --- | --- |
| How it is described | Uses annotations on components and methods. | Uses a builder to construct registration objects. |
| Organization | Defines the command close to the handler method. | Can describe commands separately from business logic classes. |
| Explicitness | Concise and readable for simple commands. | Explicit when configuring commands and input step by step. |
| Best suited for | Commands that map naturally to methods on a Spring bean. | Commands needing Java-based configuration or an explicit registration structure. |

You do not have to convert every command to a single style. Choose the declaration approach that suits your application's organization and verify your Spring Shell version to ensure API compatibility. If both styles declare the same command name, avoid duplicate registrations because command resolution becomes unpredictable.

## Key Points When Designing Registrations

**Command names must be unique within the catalog.** Choose names that reflect actions or functional domains, and keep naming consistent across related commands.

**Metadata must match actual runtime behavior.** If an option is marked required while the handler still handles missing values, or if a description states one data type while the registration declares another, the user experience becomes confusing. Treat names, descriptions, types, and required flags as part of the CLI contract.

**Let the parser process input.** Handlers should read parsed values from the context. Do not manually split raw command strings inside a target to re-parse options and arguments, as that duplicates the parser's responsibility.

**Keep handlers focused on command orchestration.** Move business logic into regular Spring services and invoke those services from the target. This lets you test business logic independently of shell interaction mechanics.

**Avoid creating a parallel catalog unnecessarily.** Use the configuration and registration mechanisms provided by Spring Shell. Maintaining a separate command list makes it easy for that list to drift out of sync with the registrations used by the parser and other shell features.

## Common Errors and How to Check Them

| Symptom | Cause to Check |
| --- | --- |
| Shell does not recognize the command | Registration was not created or not picked up by the framework; check the configuration Spring bean and command name. |
| Option is not recognized | Option name entered by the user does not match declared `longNames` or `shortNames`. |
| Reports missing required value | Option is marked `required()` but the invocation omitted that option. |
| Handler receives unexpected values | Check the declared data type, how the user passes the value, and how it is read from the context. |
| Help or suggestions are unclear | Add or refine command and option descriptions in the registration. |
| Unpredictable behavior when invoking a command name | Check whether multiple definitions share the same command name. |

When verifying a command, check all three layers: the registration appears in the application, the parser understands the input properly, and the target performs the intended work. Testing only the handler method is not enough to catch registration or option-parsing mistakes.

## Testing Commands

Testing can be divided into the following levels:

1. **Business logic tests:** test the service invoked by the target with standard unit tests. These tests do not need to start the shell.
2. **Spring configuration tests:** initialize the application context to verify that command registrations are created and picked up by the framework.
3. **CLI integration tests:** execute commands with representative inputs, including valid cases, missing required options, invalid options, and values containing spaces. Verify both outputs and error messages.
4. **Discoverability tests:** verify that help and auto-completion accurately reflect declared names, descriptions, and options.

For the `greet` example, basic test cases include `greet --name Lan`, invoking without `--name`, and invoking with a name containing spaces wrapped in quotes. These cases verify registration, option parsing, and how the target reads from the context.

## Notes on Version 3.x

Spring Shell 3.x has its own command registration and catalog model, though specific builder signatures and configuration capabilities may vary across the minor versions a project uses. When applying examples to a project, cross-check your actual Spring Shell dependency and the API documentation for that exact version. Avoid pasting a configuration snippet from another version into your application without checking compatibility.

Keep the core relationship in mind: `CommandRegistration` describes a command and its target; `CommandCatalog` manages the collection of those descriptions so the parser and other shell features can look them up. When both components are configured consistently, Spring Shell can parse input, execute commands, and provide help based on a single command model.
