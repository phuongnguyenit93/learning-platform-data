# Command Lookup in the Version-Appropriate Catalog or Registry

When a user enters a command, Spring Shell needs to determine which registered command in the application corresponds to that input. This lookup happens after the shell receives and parses the command line, but before it invokes the handling logic. Commands can be declared via annotations, created as beans, or registered dynamically; Spring Shell gathers them into a command management structure for use by the parser and other components.

The name of this management structure varies by Spring Shell version. The 2.x and 3.x lines use `CommandCatalog` together with `CommandRegistration`. The Spring Shell 4.0.x documentation uses `CommandRegistry` together with `Command`. When reading source code, writing extensions, or upgrading a project, you must identify the exact version before looking up the corresponding classes and methods.

## What Role Does the Catalog or Registry Play?

A registered command typically carries more information than just the command name: descriptions shown in help, aliases, arguments and options, conversion/validation rules, availability conditions, and the execution target. The catalog or registry manages the set of commands known to the shell so that other components can look them up.

Do not confuse this structure with the Spring `ApplicationContext` or bean registry. The application context manages application beans. Spring Shell detects or receives command beans/definitions, converts them into the version-appropriate command representation, and stores them in the catalog or registry. When the user enters a command, the parser works with Spring Shell's command model rather than scanning every bean in the application on each input.

```mermaid
flowchart TD
    A[Bean containing command or programmatic definition] --> B[Command detection and registration]
    B --> C[Catalog or registry]
    U[User enters command line] --> P[Parser extracts tokens and command name]
    P --> L[Look up command name or alias]
    C --> L
    L --> D{Command found?}
    D -- No --> E[Report command not found]
    D -- Yes --> V[Check availability, bind arguments, and validate]
    V --> X[Execute command target]
    X --> O[Process and display result]
```

This diagram illustrates the conceptual flow. Specific parser details, data structures, and API names depend on the version. The key point is that a command must be registered for the shell to find it; only after finding the command does the shell proceed to parameter processing and execution.

## Identifying the API by Version

| Version line | Command management structure | Common registration model | Notes |
|---|---|---|---|
| Spring Shell 2.1.x | `CommandCatalog` | `CommandRegistration`, legacy `@ShellComponent` and `@ShellMethod` annotations | The catalog manages registrations and supports dynamic registration/unregistration |
| Spring Shell 3.0.x–3.4.x | `CommandCatalog` | `CommandRegistration`; starting in 3.1 there is the new `@Command` annotation model alongside the legacy model | `CommandRegistration` can be declared as a bean or registered directly with the catalog |
| Spring Shell 4.0.x | `CommandRegistry` | `Command` bean or `@Command` method in a component | The registry holds the set of commands and supports lookup by name, alias, or prefix |

This table helps orient you when reading documentation; it is not a substitute for checking the actual version in your project. When using another release or a snapshot branch, open the API documentation for that exact version instead of assuming a class exists across every major version.

### Spring Shell 2.1.x and 3.x: `CommandCatalog`

`CommandCatalog` is the interface that manages `CommandRegistration` instances. In the 3.x API, the catalog has the following primary operations:

- `register(...)`: adds one or more `CommandRegistration` instances.
- `unregister(...)`: removes a registration by command name or by registration object.
- `getRegistrations()`: returns a map of registrations keyed by command name.

The map returned by `getRegistrations()` is a copy. Modifying this map does not register or remove commands from the catalog; call `register()` or `unregister()` to update the catalog.

Example of creating a registration using the programmatic API in Spring Shell 3.x:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.shell.command.CommandRegistration;

@Bean
CommandRegistration findCustomerCommand() {
    return CommandRegistration.builder()
            .command("customer-find")
            .withTarget()
                .function(context -> {
                    String id = context.getOptionValue("id");
                    return "Looking up customer " + id;
                })
            .and()
            .withOption()
                .longNames("id")
            .and()
            .build();
}
```

When `CommandRegistration` is declared as a bean, Spring Shell's auto-configuration registers it in the catalog. If the application needs to add or remove commands at runtime, it can interact directly with `CommandCatalog`:

```java
catalog.register(registration);

CommandRegistration found = catalog.getRegistrations()
        .get("customer-find");

catalog.unregister("customer-find");
```

`found` is the registration looked up by command name key. If the key does not exist, the result is `null`; check before using it. This example demonstrates catalog operations, assuming `catalog` and `registration` have already been provided by the application configuration.

#### CommandResolver and CommandCatalogCustomizer

When the set of commands needs to be determined dynamically, Spring Shell 3.x provides `CommandResolver`. A resolver returns a list of `CommandRegistration` instances to include in command resolution. This is useful when commands depend on application configuration or state.

```java
import java.util.List;
import org.springframework.shell.command.CommandRegistration;
import org.springframework.shell.command.CommandResolver;

class FeatureCommandResolver implements CommandResolver {

    private final List<CommandRegistration> registrations;

    FeatureCommandResolver(List<CommandRegistration> registrations) {
        this.registrations = registrations;
    }

    @Override
    public List<CommandRegistration> resolve() {
        return registrations;
    }
}
```

This snippet illustrates the resolver contract; in an application, the list can be built from configuration or precomputed state. The Spring Shell documentation notes that the resolver is invoked every time commands are resolved. If `resolve()` performs network queries, slow data reads, or heavy computation, command input handling may lag. Avoid expensive work inside the resolver; you can precompute or pre-update data, use a cache with clear invalidation rules, or register/unregister when state changes.

`CommandCatalogCustomizer` lets you customize the catalog during configuration, such as adding registrations or adjusting the default command set. Use a customizer for centralized configuration changes at startup; use dynamic registration when the command set genuinely needs to change at runtime.

### Spring Shell 4.0.x: `CommandRegistry`

In the Spring Shell 4.0.x documentation, `CommandRegistry` is the class that manages the `Command` instances known to the shell. According to this version's API, you can:

- `getCommandByName(name)`: find a command by name.
- `getCommandByAlias(name)`: find a command by alias.
- `getCommands()`: retrieve the set of registered commands.
- `getCommandsByPrefix(prefix)`: retrieve commands whose names start with a prefix.
- `registerCommand(command)` and `unregisterCommand(command)`: register or remove a command.

By default, Spring Shell loads commands defined in the application context into the registry. Therefore, a component-scan issue or registration configuration mistake can prevent a command from appearing in the registry even though the command method is written in the source code.

Example of looking up by name and alias in Spring Shell 4.0.x:

```java
import org.springframework.shell.core.command.Command;
import org.springframework.shell.core.command.CommandRegistry;
import org.springframework.stereotype.Component;

@Component
class CustomerCommandLookup {

    private final CommandRegistry registry;

    CustomerCommandLookup(CommandRegistry registry) {
        this.registry = registry;
    }

    Command findByName(String name) {
        return registry.getCommandByName(name);
    }

    Command findByAlias(String alias) {
        return registry.getCommandByAlias(alias);
    }

    boolean exists(String name) {
        return registry.getCommandByName(name) != null;
    }
}
```

Lookup methods can return `null` when there is no match, so callers must handle the not-found case. This example illustrates how to use the registry API; for most standard commands, the parser and shell runner already perform the lookup when processing the command line. You do not need to write a lookup class like this just to invoke regular commands.

Prefix lookup serves scenarios that need a list of candidates, such as suggestions or command completion:

```java
List<Command> candidates = registry.getCommandsByPrefix("customer-");
```

The result may contain multiple commands. Prefix lookup does not mean the shell will automatically pick and execute an arbitrary command from those candidates. At execution time, the exact command name or alias must be resolved according to the parser rules of the version in use.

## From Command Line to Selected Command

Suppose the application registers the command `customer-find` with the `--id` option. The user enters:

```text
shell:>customer-find --id C1024
```

The processing flow can be broken down into the following steps:

1. **Read and parse the line:** the shell splits the line into command name, options, and values. The parser identifies the name portion used to locate the command.
2. **Lookup:** the shell searches for a matching registration or command name in the version-appropriate catalog/registry. If aliases exist, aliases are resolved according to the registered metadata.
3. **Confirm command:** if not found, the shell returns a command-not-found message and does not invoke any target. If found, the shell proceeds to availability checks and parameter processing.
4. **Bind arguments:** the `--id` option is bound to the corresponding parameter, type-converted, and validated.
5. **Execute:** Spring Shell invokes the registered target, then passes the result to the output/display mechanism.

The catalog or registry is therefore the bridge between the name the user enters and the declared Java behavior. If lookup fails, modifying service logic will not fix it; you need to inspect the registered name, aliases, and the command discovery/registration step.

## Distinguishing Not Found from Unavailable

These two states have different meanings:

- **Not found:** the command is not in the catalog/registry, or the name entered by the user does not match any registered name/alias. The shell has no target to invoke.
- **Registered but unavailable:** the command exists, but current business conditions do not allow it to run. For example, `download` only works after the user connects to a server.

For the second case, Spring Shell supports an availability provider mechanism in versions that provide the corresponding API. The provider returns the availability status or the reason the command cannot run yet. The shell can explain that the command exists but is currently unavailable, instead of mistakenly reporting that the command does not exist.

If a command always belongs to the application but can only run when a condition is met, express that condition using availability. If a command is genuinely added or removed depending on enabled features, accounts, or session state, consider dynamic registration/unregistration using the version's API. Distinguishing the two cases ensures help output and error messages accurately reflect the application state.

## How the Catalog/Registry Relates to Help and Auto-Completion

The list of registered commands is a vital data source for discovery features:

- The `help` command can list registered commands and descriptions, along with option information.
- The completion mechanism can retrieve command and option names to suggest when the user presses Tab.
- Listing tools or runtime documentation generators can use metadata in the catalog/registry to present commands by group.
- Dynamic commands need to be updated in the catalog/registry so discovery features observe the corresponding changes.

In Spring Shell 3.x, APIs related to command suggestions may accept `CommandCatalog`; in Spring Shell 4.0.x, components such as the command completer work with `CommandRegistry`. This is another example showing why you should not copy classes or configurations across versions without checking the API.

## Common Command Lookup Errors

| Symptom | Possible cause | How to check |
|---|---|---|
| Typing a command results in command not found | Registered name differs from the typed name; command has not been discovered or registered | Check annotations, name/key, component scan, and the command set in the catalog/registry |
| Command is in source code but missing from help | Bean was not created, class was excluded from scanning, or target was not enabled | Check Spring configuration and the version-appropriate registration mechanism |
| Alias does not work | Alias was not declared or was not included in the registration | Check alias metadata and the version's lookup behavior |
| Command appears after login but still cannot run | Command is registered but availability requirements are not satisfied | Check the provider, connection state, and unavailable reason |
| Tab suggestions are slow | Resolver or suggestion source performs expensive work on every resolution | Measure resolver latency, cache data, or update commands on state events |
| New command does not appear after enabling a feature | Registry/catalog was not updated or completion cache does not reflect the change | Check register/unregister calls and completion component lifecycle |
| Code fails to compile because `CommandCatalog` or `CommandRegistry` is missing | Example uses an API from a different version | Check dependencies and open documentation for the exact version |

When commands have duplicate names or aliases, design stable names and check for conflicts directly in configuration. Do not rely on bean scan order or registration order to guess which command will be chosen; conflict handling is a detail that must be verified against the specific version's API.

## Testing the Lookup Process

A command test suite should cover registration, lookup, and execution:

1. Initialize the shell context and verify that the expected command is registered.
2. Invoke the command by its exact name, verifying the target is called and the result is correct.
3. If aliases exist, invoke via alias and verify the same command is selected.
4. Invoke a non-existent name, verifying the shell returns an appropriate message and does not call another target.
5. Verify prefix completion returns the expected candidates, without treating the candidate list as an execution.
6. For dynamic commands, verify the command appears after registration and disappears after unregistration.
7. For commands with availability, test both the available state and the message when preconditions are not met.
8. Run tests against the exact dependency version the application will package to catch API differences early.

You should test targets/services independently to verify business logic, and also run integration tests with Spring Shell to confirm the parser actually locates the right command. Calling the Java method directly does not test the catalog, registry, aliases, or name resolution process.

## Workflow for Lookup Investigation in a Project

When you need to read or customize the command lookup mechanism, determine the Spring Shell version first:

1. Check the direct dependency version or BOM managing `spring-shell` in Maven/Gradle.
2. Open the reference and API documentation for that exact version.
3. Locate the command management structure name: `CommandCatalog` in 2.x/3.x or `CommandRegistry` in the 4.0.x documentation.
4. Check where commands are discovered and registered: annotations, programmatic beans, resolvers, or dynamic operations.
5. Trace the parser and command execution to understand how names are resolved and targets are invoked.
6. Test the primary name, aliases, not-found cases, and dynamic commands before changing configuration.

Do not take an API example from another major version's documentation and merely rename imports until it compiles. Registration models, stored object types, and extension points can change across versions. By using the public abstractions appropriate for your version, the application keeps a clear lookup flow and minimizes reliance on internal implementation details.

## Version-Specific References

- [Spring Shell 2.1.1 Reference Documentation](https://docs.spring.io/spring-shell/docs/2.1.1/site/reference/htmlsingle/) — Technical Introduction, Command Catalog section.
- [Spring Shell 3.1.5 Reference Documentation](https://docs.spring.io/spring-shell/docs/3.1.5/docs/index.html) — Registration, Command Parser, and Command Catalog sections; includes both legacy annotations and the new annotation model.
- [Spring Shell 3.0.8 API: CommandCatalog](https://docs.spring.io/spring-shell/docs/3.0.8/api/org/springframework/shell/command/CommandCatalog.html) — `getRegistrations`, `register`, and `unregister` methods.
- [Spring Shell 4.0.x: Command Registration](https://docs.spring.io/spring-shell/reference/commands/registration.html) — annotation/programmatic models and `CommandRegistry`.
