# Choosing a Consistent Declaration Model for Each Part of an Application

Spring Shell provides ways to describe commands so the application knows which commands exist, how users pass options and arguments, how handlers are invoked, and how commands are presented in help output. During development, you may encounter two common declaration styles: placing annotations directly on Java classes and methods, or registering commands with the `CommandRegistration` API through Spring configuration.

Both approaches serve the same purpose but organize source code differently. Annotations place command metadata close to the handler method. `CommandRegistration` describes commands explicitly using a structured configuration. Choosing the right model for each part of the application helps the development team read, modify, and test commands according to a stable convention.

What needs to be consistent is the command ownership boundary. A group of commands belonging to the same feature should have an easily recognizable declaration style and avoid duplicate registrations. The application as a whole may use different models across different groups when that combination is intentional, has clear boundaries, and matches the Spring Shell version in use.

## Two Command Declaration Models

### Annotation Model

With the annotation model, Spring Shell detects components and annotated methods to create commands. Common annotations include:

- `@ShellComponent` marks a class containing commands.
- `@ShellMethod` declares a method as a command and provides its name and description.
- `@ShellOption` describes an option, default value, and parameter input characteristics.

Example of a command greeting a user:

```java
@ShellComponent
public class GreetingCommands {

    private final GreetingService greetingService;

    public GreetingCommands(GreetingService greetingService) {
        this.greetingService = greetingService;
    }

    @ShellMethod(key = "greet", value = "Send a greeting")
    public String greet(
            @ShellOption(value = "--name", defaultValue = "World") String name) {
        return greetingService.greet(name);
    }
}
```

Users can invoke `greet` or `greet --name Linh`. The command name, description, and options sit right next to the handler method, making it easy for readers to follow a command from declaration to business call. `GreetingService` remains a separate component; the command method merely forwards input and returns the result.

The annotation model generally fits when the command set is fixed in source code, each command maps naturally to a Java method, and the team prefers concise declarations. It is also convenient when an existing project already has many commands following this convention and has no need to change its registration approach.

### Registration Model with `CommandRegistration`

With explicit registration, commands are constructed via a builder and typically exposed as Spring configuration beans. Command name, description, options, and handler function are declared within a single structure:

```java
@Configuration
public class GreetingCommandConfiguration {

    private final GreetingService greetingService;

    public GreetingCommandConfiguration(GreetingService greetingService) {
        this.greetingService = greetingService;
    }

    @Bean
    CommandRegistration greetingCommand() {
        return CommandRegistration.builder()
                .command("greet")
                .description("Send a greeting")
                .withOption()
                    .longNames("name")
                    .description("Recipient name")
                    .type(String.class)
                    .defaultValue("World")
                    .and()
                .withTarget()
                    .function(context -> {
                        String name = context.getOptionValue("name");
                        return greetingService.greet(name);
                    })
                    .and()
                .build();
    }
}
```

The command can still be invoked via `greet` or `greet --name Linh`. The difference lies in how it is described: the builder expresses every part of the command explicitly rather than inferring structure from method annotations.

This model is useful when command registration must be controlled through configuration, when commands are generated conditionally or from configuration data, or when command metadata should be centralized in one place. It can also suit teams that prefer seeing option and target structures clearly in configuration instead of scattering metadata across method signatures.

The builder API and component composition capabilities depend on the Spring Shell version. The example above illustrates the structure of `CommandRegistration`; verify method names, data types, and option-value retrieval against the documentation for your project's exact version before applying it.

## Comparing Models to Make a Choice

| Criterion | Annotations | `CommandRegistration` |
| --- | --- | --- |
| How it is described | Annotations on Java classes and methods | Builder creating command registration objects |
| Location of metadata | Close to the handler method | Inside registration configuration |
| Conciseness | Usually less code for static commands | More explicit, potentially more verbose |
| Configuration-driven command sets | Usually requires organizing components and appropriate scan conditions | Convenient when building registrations from configuration or conditions |
| Best suited for | Stable command groups where declarations map to methods | Groups needing explicit or flexible registration configuration |
| What to control | Component scanning and annotation conventions | Builder structure, registration beans, and command-creation logic |

Neither model automatically makes business logic better. Architectural quality still depends on keeping commands in the role of adapters, placing business rules in the proper layer, and testing the commands thoroughly.

When choosing, consider these questions:

1. **Are commands static in source code?** If names, options, and handlers change mainly across software releases, annotations are usually simpler and easier to read. If the command set needs to be assembled from configuration or runtime conditions, explicit registration can be more convenient.
2. **What conventions does the team already follow?** If most commands in a feature already use annotations and work reliably, continuing that convention lowers maintenance cost. Only switch models when there is a concrete benefit.
3. **Who owns command registration?** If a command belongs to a clear business component, annotations keep the declaration beside the handler. If commands are assembled by a configuration class or integration module, `CommandRegistration` can make that boundary clearer.
4. **What does the current version support?** Check the Spring Shell, Spring Boot, and Java versions along with the APIs present in actual dependencies. Do not choose a model based solely on an example from a different version.
5. **Which approach is easier to test and operate in the project?** Evaluate how easily you can verify command names, options, default values, help output, and behavior on invalid input.

## Consistency by Feature Scope

Consistency does not mean every command across the entire application must use a single declaration style. In large or transitioning applications, conventions can be set per module or feature group. What matters is that developers know which group a command belongs to, where it is registered, and how to add new commands to that group.

For example, an application might be organized as follows:

| Scope | Chosen Model | Rationale |
| --- | --- | --- |
| `customer` | Annotations | Fixed commands; handlers live inside the feature's component |
| `maintenance` | `CommandRegistration` | Command list is constructed from environment configuration |
| `reporting` | Annotations | Reporting commands have a stable structure and change infrequently |

This is an illustrative organization. Small projects may need only one model for all commands. Projects undergoing migration can maintain two models across separate scopes, provided the mix is clearly documented and controlled.

Define concrete conventions for each scope:

- Which package or module owns the commands.
- Which declaration model is used for new commands.
- Naming rules for commands, options, aliases, and help descriptions.
- Where input handling, result formatting, and error mapping live.
- How commands are tested and how duplicate registrations are caught.

Avoid declaring the same command name in both an annotated component and a `CommandRegistration` bean. When multiple sources register the same name, conflicts or ambiguity over which command runs can arise depending on how the version handles registration. Each command needs a single owner.

## Keeping Business Architecture Independent of the Declaration Model

The two models only determine how Spring Shell recognizes and registers commands. They should not dictate where business rules live.

In both cases, the command adapter should do the following:

- Receive options and arguments from the user.
- Convert input data into a use-case request.
- Call the application service via dependency injection.
- Format results into content suitable for the terminal.
- Handle known errors at the interface boundary and return appropriate error outcomes.

Rules such as authorization checks, calculations, state transitions, and repository coordination belong in the application or domain layer. Do not put those rules inside annotations, command registration lambdas, or configuration classes simply because the declaration model allows writing logic there.

For example, both models can call the same service:

```java
@Service
public class GreetingService {

    public String greet(String name) {
        if (name == null || name.isBlank()) {
            throw new IllegalArgumentException("Name must not be blank");
        }
        return "Hello, " + name.trim() + "!";
    }
}
```

If you later switch the declaration style from annotations to `CommandRegistration`, `GreetingService` does not need to change. Likewise, a REST adapter or background job can call the same service without depending on Spring Shell.

## Controlled Model Migration

When part of an application needs to switch models, migrate one command group at a time while preserving observable behavior.

1. **Inventory existing commands.** Record names, aliases, descriptions, options, data types, default values, required flags, and corresponding handlers.
2. **Verify the target version.** Check dependencies and documentation for the Spring Shell version your app uses; confirm the target API supports every capability existing commands need.
3. **Pick a small scope.** Choose a command group with clear boundaries rather than migrating the entire application at once unnecessarily.
4. **Migrate metadata and handlers.** Keep command names, options, aliases, defaults, descriptions, and input handling intact. Continue calling the same application service.
5. **Test before removing the old declaration.** Verify the command appears exactly once, help reflects accurate metadata, and valid and invalid inputs produce the same outcomes as before.
6. **Remove the old registration and update conventions.** Once the new group works, delete the old registration source for migrated commands and document the model to use for future commands.

Do not keep two registrations of the same command around long-term as a fallback. If you need to run them side by side for comparison in a test environment, use distinct command names and set a clear point to remove the old definition.

## Testing for Consistency

Tests should verify both command behavior and registration conventions:

| Aspect to Verify | Verification Question |
| --- | --- |
| Registration | Does each expected command appear exactly once? |
| Names and aliases | Were command names and aliases preserved after switching models? |
| Options and arguments | Are data types, required flags, and default values correct? |
| Help | Are command and option names and descriptions complete and clear? |
| Invalid input | Are conversion errors or missing options reported as expected? |
| Business logic | Does the command invoke the right use case and present results properly? |
| Exit codes | When invoked from scripts, are success and failure represented by appropriate exit codes? |

Unit tests for application services verify business rules without starting Spring Shell. Command integration tests verify registration, input parsing, handler invocation, and result presentation. Both test layers are necessary because a command can register properly yet call the wrong service, or the service can be right while input metadata is misdeclared.

## Common Mistakes When Choosing a Model

| Practice | Consequence | How to Handle |
| --- | --- | --- |
| Picking different models per developer preference within the same command group | Unpredictable structure and harder onboarding | Standardize conventions per module or feature |
| Registering the same command via both annotations and the builder | Can cause duplicate names or confusing registration behavior | Assign a single owner source for each command |
| Changing options or defaults while migrating models | Existing scripts and users may break | Inventory metadata and run compatibility tests before switching |
| Putting business logic into configuration lambdas or command methods | Logic becomes hard to reuse and test independently | Move logic into application services or domain models |
| Using APIs from examples of a different version | Compilation errors or runtime behavior differences | Cross-check dependencies and documentation for the exact version |
| Maintaining two registration styles without ownership rules | Developers do not know where to add or edit commands | Document scopes and applicable models in the module structure |

## Conventions Before Adding a New Command

Before creating a command, identify the module that owns it and check that command group's conventions. Use the model chosen for that scope, follow naming and metadata rules, and call application services via dependency injection. If a technical reason requires changing models, update the scope's conventions and migrate related commands in a single tested change.

Choosing a consistent declaration model makes commands easy to locate, extend, and hand off across team members. When command boundaries stay clean, teams can evolve registration styles according to requirements and Spring Shell versions without leaking changes into the application's business logic.
