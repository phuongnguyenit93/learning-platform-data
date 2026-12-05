# CommandCatalog and the Lifecycle of Adding or Removing Commands in 3.x

Spring Shell 3.x lets you build commands in Java code via `CommandRegistration`, then manage registered commands in a `CommandCatalog`. As a result, an application can add or remove commands while running—for example, enabling an admin command group after login, exposing commands only for an active module, or removing a command when a session ends.

This mechanism fits when the command list depends on application state. It is also useful when you want to build commands from configuration or a business service. To use it properly, distinguish between defining a command, adding it to the catalog, and executing it when the user invokes it.

This lesson focuses on the Spring Shell 3.x API: how to create `CommandRegistration`, how to inject and use `CommandCatalog`, how to register/unregister commands, the roles of `CommandCatalogCustomizer` and `CommandResolver`, and how to test this lifecycle. Spring Shell 4.x changed some parts of the API, so examples should be checked against your project's dependency version.

## 1. Three Components in Programmatic Command Registration

The Spring Shell 3.x programmatic model revolves around three components:

- **`CommandRegistration`** describes a command: name, description, parameters, aliases, availability, interaction mode, and execution target.
- **`CommandCatalog`** manages the `CommandRegistration` instances that the shell can resolve and invoke.
- **Command target** is the code invoked when the command executes. The target can be a method on a POJO, a `Function`, or a `Consumer`.

You can visualize the relationship as follows:

~~~mermaid
flowchart TD
    A["Application creates CommandRegistration"] --> B["CommandCatalog"]
    B --> C["Registered command list"]
    C --> D["Parser receives command line"]
    D --> E["Find matching registration"]
    E --> F["Invoke command target"]
    F --> G["Return result / output"]
    H["Application changes state"] --> I["register(...) or unregister(...)"]
    I --> B
~~~

`CommandRegistration` is the descriptor of how a command behaves. `CommandCatalog` is where those descriptors are managed during a shell session. Creating a `CommandRegistration` object does not automatically make the command callable; the object must be registered in the catalog or supplied through a registration mechanism auto-configured by Spring Shell.

The main types in Spring Shell 3.x reside in the `org.springframework.shell.command` package, for example:

~~~java
import org.springframework.shell.command.CommandCatalog;
import org.springframework.shell.command.CommandRegistration;
import org.springframework.shell.command.CommandContext;
~~~

## 2. Creating a CommandRegistration

You can create a command using `CommandRegistration.builder()`. The builder lets you declare the command name, description, target, and options.

Minimal example:

~~~java
CommandRegistration registration = CommandRegistration.builder()
        .command("report export")
        .description("Export the current report")
        .withTarget()
            .function(context -> "Report exported")
            .and()
        .build();
~~~

The command is named `report export`. Once registered, the user can invoke it from the shell. The Function returns a string; Spring Shell uses the return value as the command output.

### 2.1. Naming Commands and Subcommands

The `command(...)` attribute accepts one or more strings. Spring Shell splits words to form the full command path. Thus, the following two forms can describe the same command:

~~~java
.command("report export")
~~~

~~~java
.command("report", "export")
~~~

For multi-level commands, use consistent naming so users can discover them easily via help. For example:

- `project list`
- `project select`
- `report export`
- `admin user disable`

The full command name is also the basis for removing a command with `unregister(String... commandName)`. You must pass the exact registered name.

### 2.2. Declaring Options and Targets

A command can read option values from `CommandContext`. The example below declares the `--format` option with a default value of `csv`:

~~~java
CommandRegistration registration = CommandRegistration.builder()
        .command("report export")
        .description("Export the current report")
        .withTarget()
            .function(context -> {
                String format = context.getOptionValue("format");
                return "Export format: " + format;
            })
            .and()
        .withOption()
            .longNames("format")
            .type(String.class)
            .defaultValue("csv")
            .and()
        .build();
~~~

Users can invoke:

~~~text
shell:> report export
Export format: csv

shell:> report export --format json
Export format: json
~~~

A `Function` target receives `CommandContext`. The context provides option values already processed by the parser. If the target returns a value, that value is printed to the shell. If you need to write output explicitly, you can use a `Consumer` and obtain a writer from the context according to your version's API.

### 2.3. Targets Can Be a Method, Function, or Consumer

Spring Shell 3.x supports multiple ways to bind a command to its execution handler.

**Method on a POJO:**

~~~java
public class ReportCommandTarget {

    public String export(String format) {
        return "Export format: " + format;
    }
}

ReportCommandTarget target = new ReportCommandTarget();

CommandRegistration registration = CommandRegistration.builder()
        .command("report export")
        .withTarget()
            .method(target, "export")
            .and()
        .withOption()
            .longNames("format")
            .type(String.class)
            .and()
        .build();
~~~

**Function:**

~~~java
CommandRegistration registration = CommandRegistration.builder()
        .command("report export")
        .withTarget()
            .function(context -> {
                String format = context.getOptionValue("format");
                return "Export format: " + format;
            })
            .and()
        .withOption()
            .longNames("format")
            .type(String.class)
            .and()
        .build();
~~~

**Consumer:**

~~~java
CommandRegistration registration = CommandRegistration.builder()
        .command("report print")
        .withTarget()
            .consumer(context -> {
                context.getTerminal().writer().println("Report is ready");
            })
            .and()
        .build();
~~~

A method target works well when you already have a dedicated handler class. Function is convenient when you need direct context access and return a result. Consumer fits when a command writes output explicitly and does not need to return a value.

In a Spring application, keep business logic in services and have targets call those services. Avoid putting all data processing, database access, and business rules inside command registration lambdas.

## 3. CommandCatalog Manages Registered Commands

`CommandCatalog` defines the contract for managing active `CommandRegistration` instances. In Spring Shell 3.x, the key operations are:

| Method | Effect |
|---|---|
| `register(CommandRegistration... registration)` | Adds one or more command registrations |
| `unregister(String... commandName)` | Removes a command by name |
| `unregister(CommandRegistration... registration)` | Removes a command by registration object |
| `getRegistrations()` | Gets a map of current registrations |
| `of()` | Creates a default catalog instance |

Direct usage example:

~~~java
CommandRegistration registration = CommandRegistration.builder()
        .command("maintenance status")
        .description("Show maintenance status")
        .withTarget()
            .function(context -> "Maintenance mode is active")
            .and()
        .build();

commandCatalog.register(registration);

// When the command is no longer needed:
commandCatalog.unregister("maintenance status");
~~~

You can also unregister using the exact registration object:

~~~java
commandCatalog.register(registration);

// Unregister this specific registration:
commandCatalog.unregister(registration);
~~~

Using the command name is convenient when you only need to unregister by identifier. Using the registration object is convenient when the managing component already holds the created object and wants to remove that exact registration.

### 3.1. Injecting the Catalog Managed by Spring Shell

In a Spring Boot application with the Spring Shell starter and corresponding auto-configuration, you can inject `CommandCatalog` into the bean managing command lifecycles:

~~~java
@Component
public class DynamicCommandManager {

    private final CommandCatalog commandCatalog;

    public DynamicCommandManager(CommandCatalog commandCatalog) {
        this.commandCatalog = commandCatalog;
    }
}
~~~

Do not create a new `CommandCatalog.of()` inside each command manager if your goal is to update the running shell's command list. A new catalog is an independent instance; registering into it does not modify the catalog used by the shell.

If you assemble the application manually without auto-configuration, ensure the catalog is created and properly shared with the command resolution component. In standard Spring Boot applications, prefer using the bean configured by Spring Shell.

### 3.2. Reading the Current List of Commands

`getRegistrations()` returns a map of managed `CommandRegistration` objects keyed by name. The returned map is a copy, not a place to mutate the command list.

~~~java
Map<String, CommandRegistration> registrations =
        commandCatalog.getRegistrations();

registrations.forEach((name, registration) ->
        System.out.println(name + " - " + registration.getDescription()));
~~~

You can use this copy to inspect or display status. Do not call `registrations.remove(...)` expecting the command to be removed from the shell. To modify the catalog, use `register(...)` or `unregister(...)`.

## 4. Registering Commands at Application Startup

If a command is always present during a run, you can declare `CommandRegistration` as a Spring bean. Spring Shell 3.x auto-configuration adds beans of this type to the catalog.

~~~java
@Configuration
public class ReportCommandConfiguration {

    @Bean
    CommandRegistration reportExportCommand(ReportService reportService) {
        return CommandRegistration.builder()
                .command("report export")
                .description("Export the current report")
                .withTarget()
                    .function(context -> {
                        String format = context.getOptionValue("format");
                        return reportService.export(format);
                    })
                    .and()
                .withOption()
                    .longNames("format")
                    .type(String.class)
                    .defaultValue("csv")
                    .and()
                .build();
    }
}
~~~

This approach suits commands whose lifecycle is tied to the application: the command is created and registered when the context starts, then remains available for as long as the shell runs.

You can use `CommandRegistration.BuilderSupplier` if multiple commands share builder configuration rules. Spring Shell provides a default builder supplier so each builder retrieval produces a fresh builder. This reduces boilerplate when configuring options, help, or shared settings.

## 5. Customizing the Catalog at Startup

`CommandCatalogCustomizer` is a functional interface that accepts a `CommandCatalog` and lets you modify the catalog during auto-configuration.

Example:

~~~java
@Configuration
public class InitialCatalogConfiguration {

    @Bean
    CommandCatalogCustomizer maintenanceCommandCustomizer() {
        return catalog -> {
            CommandRegistration registration = CommandRegistration.builder()
                    .command("maintenance status")
                    .description("Show maintenance status")
                    .withTarget()
                        .function(context -> "Maintenance mode is inactive")
                        .and()
                    .build();

            catalog.register(registration);
        };
    }
}
~~~

Spring Shell invokes customizers while configuring the catalog. This is a good place to add extra commands at startup based on application configuration.

Distinguish the two mechanisms:

- **CommandRegistration bean:** declare a registration as a bean so Spring Shell registers it automatically.
- **CommandCatalogCustomizer:** receive the catalog and perform customization operations on it.

Do not register the same command through multiple mechanisms without explicit intent. For example, having the exact same registration both auto-registered as a bean and re-registered by a customizer can cause conflicts or unintended behavior.

## 6. Adding and Removing Commands at Runtime

The strength of `CommandCatalog` is modifying the command list while the shell is running. For example, administrative commands appear only after the user enables maintenance mode.

### 6.1. Building a Command Manager

The following example illustrates a bean managing the `maintenance status` command. When maintenance mode is enabled, the manager registers the command. When disabled, the manager removes the command.

~~~java
package com.example.cli.command;

import java.util.Map;

import org.springframework.shell.command.CommandCatalog;
import org.springframework.shell.command.CommandRegistration;
import org.springframework.stereotype.Component;

@Component
public class MaintenanceCommandManager {

    private static final String COMMAND_NAME = "maintenance status";

    private final CommandCatalog commandCatalog;
    private final MaintenanceService maintenanceService;

    public MaintenanceCommandManager(
            CommandCatalog commandCatalog,
            MaintenanceService maintenanceService) {
        this.commandCatalog = commandCatalog;
        this.maintenanceService = maintenanceService;
    }

    public synchronized void enableMaintenanceCommands() {
        Map<String, CommandRegistration> current =
                commandCatalog.getRegistrations();

        if (current.containsKey(COMMAND_NAME)) {
            return;
        }

        CommandRegistration registration = CommandRegistration.builder()
                .command("maintenance", "status")
                .description("Show current maintenance state")
                .withTarget()
                    .function(context -> maintenanceService.describeState())
                    .and()
                .build();

        commandCatalog.register(registration);
    }

    public synchronized void disableMaintenanceCommands() {
        commandCatalog.unregister(COMMAND_NAME);
    }
}
~~~

Key points to note:

- The manager receives the exact catalog used by the shell via constructor injection.
- The command name is declared in a constant to prevent mismatches between checking and unregistering.
- Before registering, the manager inspects the current snapshot to avoid duplicate additions in normal call flows.
- Both methods are synchronized so calls through the same manager do not concurrently execute the check-and-update sequence.

Synchronizing on the manager only coordinates calls passing through that manager instance. If multiple other components also modify the catalog, the application needs a single management coordinator or a shared synchronization strategy. Do not assume all catalog implementations or multi-threaded operations share identical thread-safety guarantees unless your version's documentation promises them.

### 6.2. Calling the Manager from a Business Workflow

A business workflow can enable or disable a command group:

~~~java
@Service
public class MaintenanceWorkflow {

    private final MaintenanceCommandManager commandManager;
    private final MaintenanceService maintenanceService;

    public MaintenanceWorkflow(
            MaintenanceCommandManager commandManager,
            MaintenanceService maintenanceService) {
        this.commandManager = commandManager;
        this.maintenanceService = maintenanceService;
    }

    public void startMaintenance() {
        maintenanceService.start();
        commandManager.enableMaintenanceCommands();
    }

    public void finishMaintenance() {
        maintenanceService.finish();
        commandManager.disableMaintenanceCommands();
    }
}
~~~

In a real application, the order of state updates and catalog updates should reflect business outcomes. If starting maintenance fails, you should not register a command whose description implies maintenance mode is active. If finishing maintenance fails, decide whether the command should remain available so users can resolve the situation.

### 6.3. Command Lifecycle Flow

~~~mermaid
sequenceDiagram
    actor User as User
    participant Workflow as MaintenanceWorkflow
    participant Manager as MaintenanceCommandManager
    participant Catalog as CommandCatalog
    User->>Workflow: Enable maintenance mode
    Workflow->>Manager: enableMaintenanceCommands()
    Manager->>Catalog: getRegistrations()
    Catalog-->>Manager: Current snapshot
    Manager->>Catalog: register(registration)
    Catalog-->>Manager: Command added
    User->>Catalog: Invoke maintenance status
    Catalog-->>User: Resolve command and execute target
    User->>Workflow: Disable maintenance mode
    Workflow->>Manager: disableMaintenanceCommands()
    Manager->>Catalog: unregister("maintenance status")
    Catalog-->>Manager: Command removed
~~~

After removal, subsequent command resolutions no longer find that registration in the catalog. Unregistering a command does not automatically cancel an already running task, close resources opened by the target, or roll back business state. Those activities must be managed separately in services or workflows.

## 7. When to Register, When to Unregister, and When to Use Availability?

Not every state change requires adding or removing commands. Choose the mechanism that matches what the user should see.

| Need | Appropriate Mechanism | Example |
|---|---|---|
| Command always belongs to the application | `CommandRegistration` bean | `help`, `version`, `project list` |
| Add commands at startup | `CommandCatalogCustomizer` | Register commands from module configuration |
| Add or remove commands during a session | `CommandCatalog.register/unregister` | Enable command groups per plugin |
| Command exists but is temporarily unusable | Availability | `download` only runs once connected |
| Command list is computed from a data source on each resolution | `CommandResolver` | Command set supplied by a dynamic, lightweight source |

For example, if the user has not logged in yet but the `profile` command still makes sense to explain status, keep the command and use Availability to report that the user is not logged in. If a plugin is not installed and none of its commands should appear, avoid registering them or unregister them.

Do not rely on command removal as the sole security mechanism. If an operation requires administrative privileges, the service must still verify permissions before executing. Whether a command appears in help is merely shell UI behavior.

## 8. How Do CommandResolver and CommandCatalogCustomizer Differ?

Spring Shell 3.x has two complementary mechanisms often mentioned alongside `CommandCatalog`.

### 8.1. CommandCatalogCustomizer

A customizer receives the existing catalog and modifies it. Spring Shell uses customizers during auto-configuration. This is suitable for adding or adjusting registrations at startup.

### 8.2. CommandResolver

`CommandResolver` is a source capable of resolving a list of `CommandRegistration` instances from state or custom data. For example, a resolver can provide commands depending on a feature list:

~~~java
import java.util.List;
import org.springframework.shell.command.CommandRegistration;
import org.springframework.shell.command.CommandResolver;
import org.springframework.stereotype.Component;

@Component
public class FeatureCommandResolver implements CommandResolver {

    private final FeatureService featureService;

    public FeatureCommandResolver(FeatureService featureService) {
        this.featureService = featureService;
    }

    @Override
    public List<CommandRegistration> resolve() {
        if (!featureService.isReportingEnabled()) {
            return List.of();
        }

        return List.of(createReportCommand());
    }

    private CommandRegistration createReportCommand() {
        return CommandRegistration.builder()
                .command("report status")
                .description("Show reporting feature status")
                .withTarget()
                    .function(context -> "Reporting is enabled")
                    .and()
                .build();
    }
}
~~~

The resolver is called every time a command is resolved. Therefore, do not perform slow network queries, large data reads, or heavy computations inside `resolve()`. If resolution takes significant time, the shell may respond sluggishly whenever it needs to look up commands.

Consider caching or maintaining a small snapshot updated when feature configuration changes. If you need to actively add or remove a command at a specific moment, `CommandCatalog.register/unregister` usually expresses the intent more clearly.

### 8.3. Comparison Table

| Mechanism | Who Determines the List? | Timing | Best When |
|---|---|---|---|
| `CommandRegistration` bean | Spring configuration | Startup | Fixed commands |
| `CommandCatalogCustomizer` | Customizer | Startup | Adding to or adjusting the initial catalog |
| `CommandCatalog.register/unregister` | Workflow or service | When state changes | Command lifecycle has explicit events |
| `CommandResolver` | Resolver | On every resolution | Command list is derived from a dynamic source and computation is fast |

## 9. Notes on Names, Duplicates, and State

### 9.1. Use a Stable Identifier

The command name is used when registering, looking up, and unregistering. If the command is `maintenance status`, use that exact name everywhere. Define the name as a constant to prevent typos.

### 9.2. Avoid Duplicate Registration

An event may fire multiple times, or a workflow may be invoked repeatedly. Before registering, check whether the command already exists. If a command needs to be replaced, perform a controlled sequence of unregistering the old registration and registering the new one.

Do not rely on the assumption that duplicate registration will always replace the old registration in the way you expect. Specific behavior must be verified against the implementation and version in use.

### 9.3. Do Not Modify the Returned Map

`getRegistrations()` returns a copy. Modifying this map only alters the caller's in-memory copy, not the catalog. All changes must go through the official API.

### 9.4. Coordinate Catalog Changes

If multiple threads or beans can add or remove commands concurrently, design a single management coordinator or shared coordination mechanism. Prevent races where one thread checks that a command does not exist while another thread just registered it.

The manager example above uses `synchronized` to illustrate coordinating calls passing through the same bean. For more complex applications, you may need locking per command group or a workflow that serializes updates.

### 9.5. The Catalog Is In-Process State

Dynamically registered commands reside in the running application's catalog. Those changes are not automatically written to configuration or persisted across restarts. When the application restarts, the command list is rebuilt from beans, customizers, resolvers, and startup initialization logic for the new run.

If feature state must survive restarts, store that state in configuration or an appropriate data store and restore corresponding commands during startup.

## 10. Testing Registration and Removal Lifecycles

Tests should verify both catalog state and the user's ability to invoke the command.

### 10.1. Testing CommandRegistration

You can verify that the registration is built with the right name, description, and options:

~~~java
@Test
void shouldCreateReportExportRegistration() {
    CommandRegistration registration = createReportExportCommand();

    assertThat(registration.getCommand()).isEqualTo("report export");
    assertThat(registration.getDescription())
            .isEqualTo("Export the current report");
}
~~~

### 10.2. Testing register and unregister

~~~java
@Test
void shouldRegisterAndRemoveMaintenanceCommand() {
    CommandRegistration registration = createMaintenanceCommand();

    commandCatalog.register(registration);

    assertThat(commandCatalog.getRegistrations())
            .containsKey("maintenance status");

    commandCatalog.unregister("maintenance status");

    assertThat(commandCatalog.getRegistrations())
            .doesNotContainKey("maintenance status");
}
~~~

This test verifies that the catalog accepts and removes a registration by name. If using Spring Shell auto-configuration, write an integration test confirming the command actually resolves and executes in the shell context.

### 10.3. Cases Worth Testing

- Command appears after registration.
- Command no longer resolves after removal.
- Repeated registration does not produce an unintended state.
- Removing a non-existent command behaves according to your version's semantics.
- Options and target still work after dynamic registration.
- Command is added only when business conditions are met.
- Command is removed when a module or session ends.
- Errors during registration creation do not cause the workflow to mark the feature as enabled.
- Concurrent calls do not leave the catalog in an inconsistent state.

In integration tests, you can invoke commands using Spring Shell's shell testing mechanisms corresponding to your project version. Checking `getRegistrations()` alone does not prove the parser, target, and output all work properly.

## 11. Common Pitfalls

| Error | Symptom | Resolution |
|---|---|---|
| Creating a new catalog instead of injecting the shell's catalog | Registration succeeds but the shell does not see the command | Use the `CommandCatalog` bean managed by Spring Shell |
| Creating `CommandRegistration` without registering it | Command does not appear | Register via bean, customizer, or `catalog.register(...)` |
| Unregistering with a mismatched name | Command stays in the catalog | Use the exact registered full name |
| Modifying the map from `getRegistrations()` | Shell does not change | Call `register` or `unregister` |
| Registering the same command multiple times | Possible conflicts or unintended replacement behavior | Check state and manage lifecycle centrally |
| Heavy work inside a resolver | Shell responds slowly when resolving commands | Keep `resolve()` fast; use caching or catalog mutation |
| Removing a command without stopping the workflow | Background tasks keep running | Manage task cancellation and resource cleanup separately |
| Using command removal in place of authorization | Service can still be called via another path | Enforce authorization checks in the service |
| Using 3.x APIs in a 4.x project | Fails to compile or mismatches registration model | Consult the migration guide and your version's APIs |

## 12. Practice Exercise: Toggling a Report Command Group

Build a Spring Shell application with a `ReportService` and a report command group that is only registered when the reporting feature is enabled.

Requirements:

1. Create `report status` and `report export` command registrations.
2. Use `CommandCatalog` to register both commands when reporting is enabled.
3. Use `getRegistrations()` to check whether commands already exist.
4. When disabling the feature, unregister both commands by name.
5. Ensure calling enable repeatedly does not create duplicate registrations.
6. Test that commands appear in help after enabling.
7. Test that commands no longer resolve after disabling.
8. Verify that the service still enforces access control when exporting reports.

Expected scenario:

~~~text
shell:> help
# Report command group is not present yet

shell:> feature enable reporting

shell:> help
# report status and report export appear

shell:> report status
Reporting is enabled

shell:> report export --format json
Report exported as json

shell:> feature disable reporting

shell:> help
# Report command group no longer appears
~~~

Once complete, add a scenario where the feature is disabled while a user is running an export. Clearly define how command removal affects subsequent invocations and how the application handles the in-progress task.

## 13. Checklist for Managing Commands Programmatically

- [ ] Choose the right Spring Shell 3.x version and import APIs from the corresponding packages.
- [ ] Create `CommandRegistration` with clear name, description, options, and target.
- [ ] Choose the right target: method, Function, or Consumer.
- [ ] Use the catalog bean actively used by the shell.
- [ ] Register commands via bean, customizer, or `register(...)` according to lifecycle.
- [ ] Unregister commands using the exact name or registration object.
- [ ] Do not mutate the map returned by `getRegistrations()` to alter the catalog.
- [ ] Avoid duplicate registrations and define a clear policy when a command already exists.
- [ ] Coordinate catalog updates if multiple threads or beans manage it.
- [ ] Keep `CommandResolver.resolve()` fast if using a resolver.
- [ ] Do not substitute hiding/removing commands for business-layer authorization.
- [ ] Manage running tasks and resources independently of command removal.
- [ ] Test catalog, parser, target, and output.
- [ ] Check APIs when migrating from Spring Shell 3.x to 4.x.

## 14. Conclusion

In Spring Shell 3.x, `CommandRegistration` describes a command and `CommandCatalog` manages registrations the shell can resolve. Applications can register commands as beans at startup, customize the catalog with `CommandCatalogCustomizer`, or dynamically add/remove commands via `register(...)` and `unregister(...)`.

`CommandResolver` fits when the command list is computed from a dynamic source on each resolution, provided that resolution remains fast. `getRegistrations()` is useful for observing catalog state; the returned map is a copy, so all mutations must go through catalog APIs.

When designing command lifecycles, choose a single management owner, use stable command names, handle duplicate registrations, coordinate concurrent updates, and keep permission checks inside services. Adding or removing commands changes what the shell can invoke in the current session; it does not replace business state management, stopping running tasks, or persisting settings across restarts.

## References

- [Spring Shell 3.1 Reference: Command Registration](https://docs.spring.io/spring-shell/docs/3.1.0/docs/index.html)
- [Spring Shell 3.1 Reference: Command Catalog](https://docs.spring.io/spring-shell/docs/3.1.0/docs/index.html)
- [Spring Shell 3.1 API: CommandCatalog](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandCatalog.html)
- [Spring Shell 3.1 API: CommandRegistration](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandRegistration.html)
- [Spring Shell 3.1 API: CommandCatalogCustomizer](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandCatalogCustomizer.html)
- [Spring Shell 3.1 API: CommandResolver](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandResolver.html)
- [Spring Shell 3.1 API: CommandContext](https://docs.spring.io/spring-shell/docs/3.1.x/api/org/springframework/shell/command/CommandContext.html)
